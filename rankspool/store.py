"""A single-user, local Mac store. Each model has its own activation history."""

import fcntl
import json
import os
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .package import model_id, verify


def label(manifest):
    return f"{manifest['name']}@{manifest['version']}"


class Store:
    def __init__(self, home: Path):
        self.home = home.expanduser().resolve()
        self.packages = self.home / "packages"

    @contextmanager
    def _state(self, write=False):
        self.packages.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.packages.is_symlink():
            raise ValueError("Package storage must be a local directory")
        path = self.home / "state.json"
        with (self.home / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
            state = json.loads(path.read_text()) if path.exists() else {"installed": {}, "history": {}}
            if (not isinstance(state, dict) or not isinstance(state.get("installed"), dict)
                    or not isinstance(state.get("history"), dict)):
                raise ValueError("Invalid local state")
            yield state
            if write:
                with tempfile.NamedTemporaryFile(mode="w", dir=self.home, delete=False) as tmp:
                    json.dump(state, tmp, indent=2, sort_keys=True)
                    tmp.write("\n")
                    tmp.flush()
                    os.fsync(tmp.fileno())
                os.replace(tmp.name, path)

    def _checked(self, state, key, fingerprint):
        if key not in state["installed"] or Path(key).name != key or key in (".", ".."):
            raise ValueError(f"Unknown package {key}")
        path = self.packages / key
        manifest = verify(path)
        if manifest != state["installed"][key] or label(manifest) != key:
            raise ValueError(f"Installed package {key} was modified")
        if manifest["model_id"] != fingerprint:
            raise ValueError("Base model fingerprint mismatch")
        return path

    def install(self, package, model):
        manifest = verify(package, model)
        key = label(manifest)
        with self._state(write=True) as state:
            dest = self.packages / key
            if dest.exists() or dest.is_symlink():
                if verify(dest) != manifest:
                    raise ValueError("Version already exists with different contents")
            else:
                with tempfile.TemporaryDirectory(dir=self.home) as staging:
                    candidate = Path(staging) / "candidate"
                    candidate.mkdir()
                    for filename in ("skill.json", "adapters.safetensors", "adapter_config.json"):
                        shutil.copyfile(package / filename, candidate / filename, follow_symlinks=False)
                    if verify(candidate) != manifest:
                        raise ValueError("Package changed during installation")
                    candidate.rename(dest)
            if state["installed"].setdefault(key, manifest) != manifest:
                raise ValueError("This release differs from the installed manifest")
        return key

    def installed(self):
        with self._state() as state:
            active = {log[-1] for log in state["history"].values() if log}
            return [(key, key in active) for key in sorted(state["installed"])]

    def inventory(self):
        """Read the version and per-model selection history in one locked snapshot."""
        if not (self.home / "state.json").exists():
            return {"installed": {}, "history": {}}
        with self._state() as state:
            return state

    def lookup(self, key, model):
        """Resolve a verified installed path without changing active history."""
        fingerprint = model_id(model)
        with self._state() as state:
            return self._checked(state, key, fingerprint)

    def activate(self, key, model):
        fingerprint = model_id(model)
        with self._state(write=True) as state:
            self._checked(state, key, fingerprint)
            log = state["history"].setdefault(fingerprint, [])
            if not log or log[-1] != key:
                log.append(key)
        return key

    def current(self, model):
        fingerprint = model_id(model)
        with self._state() as state:
            log = state["history"].get(fingerprint)
            return self._checked(state, log[-1], fingerprint) if log else None

    def rollback(self, model):
        fingerprint = model_id(model)
        with self._state(write=True) as state:
            log = state["history"].get(fingerprint)
            if not log:
                raise ValueError("Already on the base model")
            log.pop()
            if log:
                self._checked(state, log[-1], fingerprint)
            return log[-1] if log else None

    def remove(self, key):
        # Forget the installed release, keeping its immutable files for recovery.
        with self._state(write=True) as state:
            if key not in state["installed"]:
                raise ValueError("Unknown package")
            for log in state["history"].values():
                if log and log[-1] == key:
                    raise ValueError("Roll back the active package before removing it")
                log[:] = [item for item in log if item != key]
            del state["installed"][key]
