"""Single-publisher feeds signed with OpenSSH. No adapters are executed here."""

import base64
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

from .package import _HEX, _digest, _identity, _parse, verify
from .store import Store, label


_INDEX = "index.json"
_NAMESPACE = "rankspool.registry.v1"
_SMALL = 1 << 20
_LIMITS = {"skill.json": _SMALL, "adapter_config.json": _SMALL,
           "adapters.safetensors": 512 << 20}
_LICENSE = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+-]{0,95}")


def _key(key):
    name, _, version = key.partition("@")
    _identity(name, version)


def _public(path):
    fields = path.expanduser().read_text().split()
    if len(fields) < 2 or fields[0] != "ssh-ed25519":
        raise ValueError("Expected an OpenSSH Ed25519 public key")
    wire = base64.b64decode(fields[1], validate=True)
    fingerprint = base64.b64encode(hashlib.sha256(wire).digest()).decode().rstrip("=")
    return f"ssh-ed25519 {fields[1]}", "SHA256:" + fingerprint


def _ssh(operation, options, releases):
    data = json.dumps(releases, sort_keys=True, separators=(",", ":")).encode()
    result = subprocess.run(["ssh-keygen", "-Y", operation, "-n", _NAMESPACE, *options],
                            input=data, capture_output=True)
    if result.returncode:
        raise ValueError(f"Cannot {operation} registry signature. Check the publisher key and index.")
    return result.stdout.decode("ascii")


def _check_index(raw, public):
    """The trusted key comes from the caller, never from the remote server."""
    envelope = _parse(raw)
    releases, signature = envelope.get("releases"), envelope.get("signature")
    if not isinstance(releases, dict) or not isinstance(signature, str):
        raise ValueError("Invalid registry index")
    with tempfile.TemporaryDirectory() as tmp:
        allowed = Path(tmp) / "allowed"
        allowed.write_text(f"publisher {public}\n")
        sig = Path(tmp) / "index.sig"
        sig.write_text(signature)
        _ssh("verify", ["-f", allowed, "-I", "publisher", "-s", sig], releases)
    for key, record in releases.items():
        _key(key)
        if (not isinstance(record, dict)
                or set(record) != {"sha256", "model_id", "license", "withdrawn"}
                or type(record["withdrawn"]) is not bool
                or not all(isinstance(record[k], str) and _HEX.fullmatch(record[k])
                           for k in ("sha256", "model_id"))
                or not isinstance(record["license"], str) or not _LICENSE.fullmatch(record["license"])):
            raise ValueError("Malformed release in registry index")
    return releases


def _signed(releases, signing_key, public):
    signature = _ssh("sign", ["-f", signing_key], releases)
    raw = json.dumps({"releases": releases, "signature": signature}, sort_keys=True).encode()
    if len(raw) > _SMALL:
        raise ValueError("Registry index exceeds 1 MiB")
    _check_index(raw, public)
    return raw


@contextmanager
def _locked(root):
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    if root.is_symlink() or (root / ".lock").is_symlink():
        raise ValueError("Expected a local registry directory")
    with (root / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def _save_index(root, raw):
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        staged = Path(tmp) / _INDEX
        staged.write_bytes(raw)
        os.replace(staged, root / _INDEX)


def _read_index(root, public):
    path = root / _INDEX
    if not path.exists():
        return {}
    if path.is_symlink() or not path.is_file() or path.stat().st_size > _SMALL:
        raise ValueError("Invalid registry index file")
    return _check_index(path.read_bytes(), public)


def _package(root, key):
    _key(key)
    parent = root / "packages"
    if parent.is_symlink() or (parent / key).is_symlink():
        raise ValueError("Registry package paths must not be symlinks")
    return parent / key


def _check_package(path, key, record):
    info = verify(path)
    if (label(info) != key or info["model_id"] != record["model_id"]
            or _digest(path / "skill.json") != record["sha256"]):
        raise ValueError("Package does not match signed release")


def _publisher(signing_key):
    return _public(Path(str(signing_key) + ".pub"))[0]


def _commit(directory, raw, key, record, staged):
    """Index readers should see a new version only after all files have arrived."""
    _check_package(staged, key, record)
    dest = _package(directory, key)
    if dest.exists():
        raise ValueError("An unindexed package already uses this version")
    dest.parent.mkdir(exist_ok=True)
    staged.rename(dest)
    try:
        _save_index(directory, raw)
    except OSError:
        shutil.rmtree(dest)
        raise


def publish(directory: Path, package: Path, signing_key: Path, license_id: str) -> str:
    """Append a locally reviewed, immutable release and atomically expose its index."""
    if not _LICENSE.fullmatch(license_id):
        raise ValueError("Use a single license identifier such as MIT or LicenseRef-Private")
    if directory.resolve().is_relative_to(package.resolve()):
        raise ValueError("The registry must be outside the source package")
    info = verify(package)
    key = label(info)
    if any((package / file).stat().st_size > limit for file, limit in _LIMITS.items()):
        raise ValueError("Package exceeds registry size limit")
    record = {"license": license_id, "model_id": info["model_id"], "withdrawn": False,
              "sha256": _digest(package / "skill.json")}
    public = _publisher(signing_key)
    with _locked(directory):
        releases = _read_index(directory, public)
        if key in releases:
            raise ValueError("Version already published. Choose a new version.")
        raw = _signed(releases | {key: record}, signing_key, public)
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            staged = Path(tmp) / "package"
            staged.mkdir()
            for name in _LIMITS:
                shutil.copyfile(package / name, staged / name, follow_symlinks=False)
            _commit(directory, raw, key, record, staged)
    return key


def withdraw(directory: Path, key: str, signing_key: Path) -> None:
    public = _publisher(signing_key)
    with _locked(directory):
        releases = _read_index(directory, public)
        if key not in releases or releases[key]["withdrawn"]:
            raise ValueError("No active release with that version")
        releases[key]["withdrawn"] = True
        _save_index(directory, _signed(releases, signing_key, public))


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Registry redirects are disabled")


class Client:
    def __init__(self, url: str, public_key: Path, cache: Path):
        self.public, self.publisher = _public(public_key)
        if not url.strip():
            raise ValueError("Expected a registry address")
        location = urlsplit(url)
        self.opener = None
        if location.scheme or location.netloc:
            local = location.scheme == "http" and location.hostname == "127.0.0.1"
            if (not location.hostname or location.username is not None or location.query
                    or location.fragment or (not local and location.scheme != "https")):
                raise ValueError("Use a local directory, HTTPS, or HTTP on 127.0.0.1")
            self.opener = build_opener(_NoRedirect(), ProxyHandler({}) if local else ProxyHandler())
            self.url = url.rstrip("/")
        else:
            self.url = str(Path(url).expanduser().absolute())
        identity = hashlib.sha256((self.url + "\0" + self.public).encode()).hexdigest()
        self.cache = cache.expanduser() / identity

    def _download(self, relative, limit, destination):
        if self.opener is None:
            path = Path(self.url).expanduser() / relative
            if path.is_symlink() or not path.is_file():
                raise ValueError("Expected a regular registry file")
            source = path.open("rb")
        else:
            source = self.opener.open(f"{self.url}/{relative}", timeout=15)
        with source, destination.open("xb") as output:
            remaining = limit
            while chunk := source.read(min(remaining + 1, 65536)):
                remaining -= len(chunk)
                if remaining < 0:
                    raise ValueError("Registry response exceeds size limit")
                output.write(chunk)

    def _index(self, offline):
        previous = _read_index(self.cache, self.public)
        if offline:
            if not previous:
                raise ValueError("No verified registry index cached")
            return previous
        with tempfile.TemporaryDirectory(dir=self.cache) as tmp:
            path = Path(tmp) / _INDEX
            self._download(_INDEX, _SMALL, path)
            raw = path.read_bytes()
            releases = _check_index(raw, self.public)
        for key, old in previous.items():
            if releases.get(key) not in (old, old | {"withdrawn": True}):
                raise ValueError("Registry rolled back or changed a known version")
        _save_index(self.cache, raw)
        return releases

    def list(self, offline=False):
        with _locked(self.cache):
            releases = self._index(offline)
            return [dict(key=key, publisher=self.publisher, **record)
                    for key, record in sorted(releases.items()) if not record["withdrawn"]]

    def fetch(self, key, offline=False) -> Path:
        """Return a verified cache path. Installation still requires a matching local model."""
        _key(key)
        with _locked(self.cache):
            record = self._index(offline).get(key)
            if not record or record["withdrawn"]:
                raise ValueError("Unknown or withdrawn release")
            dest = _package(self.cache, key)
            if not dest.exists():
                if offline:
                    raise ValueError("Package is not cached")
                dest.parent.mkdir(exist_ok=True)
                with tempfile.TemporaryDirectory(dir=self.cache) as tmp:
                    candidate = Path(tmp) / "package"
                    candidate.mkdir()
                    for name, limit in _LIMITS.items():
                        self._download(f"packages/{key}/{name}", limit, candidate / name)
                    _check_package(candidate, key, record)
                    candidate.rename(dest)
            else:
                _check_package(dest, key, record)
            return dest


def add_parser(actions):
    group = actions.add_parser("registry", help="publish and fetch signed adapter packages")
    commands = group.add_subparsers(dest="registry_action", required=True)
    for name in ("publish", "withdraw", "serve", "list", "fetch"):
        cmd = commands.add_parser(name)
        if name in ("publish", "withdraw"):
            target = cmd.add_mutually_exclusive_group(required=True)
            target.add_argument("--directory", type=Path, help="local publishing folder")
            target.add_argument("--url", help="feed with signed uploads enabled")
            cmd.add_argument("--signing-key", type=Path, required=True, help="OpenSSH Ed25519 key")
        elif name == "serve":
            cmd.add_argument("--directory", type=Path, required=True, help="local publishing folder")
            cmd.add_argument("--port", type=int, default=8766)
            cmd.add_argument("--allow-uploads-from", type=Path, metavar="PUBLIC_KEY",
                             help="allow uploads signed by this feed's publisher")
        else:
            cmd.add_argument("--url", required=True, help="directory or feed URL")
            cmd.add_argument("--public-key", type=Path, required=True, help="trusted OpenSSH public key")
            cmd.add_argument("--offline", action="store_true", help="use the last verified snapshot")
        if name in ("withdraw", "fetch"):
            cmd.add_argument("key", metavar="NAME@VERSION")
        if name == "publish":
            cmd.add_argument("package", type=Path)
            cmd.add_argument("--license", required=True, help="single license identifier")
        if name == "fetch":
            cmd.add_argument("--model", type=Path, help="also install for this exact model")


def execute(args):
    action = args.registry_action
    if action in ("publish", "withdraw") and args.url:
        from .registry_http import push
        if action == "publish":
            return "Published " + push(args.url, args.signing_key, package=args.package,
                                        license_id=args.license)
        return "Withdrew " + push(args.url, args.signing_key, withdrawal=args.key)
    if action == "publish":
        return "Published " + publish(args.directory, args.package, args.signing_key, args.license)
    if action == "withdraw":
        withdraw(args.directory, args.key, args.signing_key)
        return "Withdrew " + args.key
    if action == "serve":
        from .registry_http import server
        with server(args.directory, args.port, args.allow_uploads_from) as httpd:
            print(f"Serving http://127.0.0.1:{httpd.server_port} (Ctrl-C to stop)", flush=True)
            try:
                httpd.serve_forever()
            except KeyboardInterrupt:
                return "Registry stopped"
    client = Client(args.url, args.public_key, args.home / "registry-cache")
    try:
        if action == "list":
            return json.dumps(client.list(args.offline), indent=2)
        path = client.fetch(args.key, args.offline)
    except HTTPException as exc:
        raise ValueError(f"Incomplete registry response: {exc}") from exc
    if args.model is not None:
        return "Installed " + Store(args.home).install(path, args.model)
    return str(path)
