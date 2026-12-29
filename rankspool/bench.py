"""Run the three fixed Studio MLX experiments in isolated, recoverable folders."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

TASKS = ("attach", "composed", "calendar")


class Benchmarks:
    def __init__(self, root):
        self.root = root
        self.runs = root / "runs"
        self.child = self.folder = None

    def _options(self, task):
        if task == "calendar":
            return []
        if task == "composed":
            package = self.runs / "4b-repeat/both"
            flags = []
        elif task == "attach":
            package = self.runs / "transfer/source-package"
            default = Path.home() / ".lmstudio/models/lmstudio-community/Qwen3-0.6B-MLX-bf16"
            flags = ["--model", str(Path(os.getenv("RANKSPOOL_MODEL", default)).expanduser())]
        else:
            raise ValueError("Unknown benchmark.")
        if not (package / "skill.json").is_file():
            raise ValueError("This check requires a local CPU experiment package.")
        return [*flags, "--package", str(package)]

    def start(self, task):
        from fcntl import LOCK_EX, LOCK_NB, flock

        options = self._options(task)
        self.runs.mkdir(exist_ok=True)
        if self.child and self.child.poll() is None:
            raise ValueError("An MLX benchmark is already running.")
        with (self.runs / ".studio-mlx.lock").open("a") as lock:
            try:
                flock(lock, LOCK_EX | LOCK_NB)
            except BlockingIOError as exc:
                raise ValueError("An MLX benchmark is already running.") from exc
            folder = Path(tempfile.mkdtemp(dir=self.runs, prefix=f"mlx-studio-{task}-"))
            with (folder / "run.log").open("x") as log:
                self.child = subprocess.Popen(
                    [str(self.root / "MLX.command"), *options, "--output", str(folder / "experiment")],
                    cwd=self.root, env={**os.environ, "PYTHONUNBUFFERED": "1"},
                    stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                    pass_fds=(lock.fileno(),), start_new_session=True)
            self.folder = folder
        return self.status()

    def calendar_package(self):
        # Only a completed, checked job is eligible. An interrupted rerun
        # must not invalidate the last usable package.
        paths = [p for p in self.runs.glob("mlx-studio-calendar-*") if p.is_dir() and not p.is_symlink()]
        for folder in sorted(paths, key=lambda p: p.stat().st_mtime_ns, reverse=True):
            package = folder / "experiment/package"
            if package.is_dir() and "scores" in self._summary(folder, "calendar", False, False):
                return package
        return None

    def preview(self, prompt):
        if not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= 400:
            raise ValueError("Enter a calendar request of 1–400 characters.")
        if any(j["running"] for j in self.status()["jobs"].values()):
            raise ValueError("Wait for the current MLX experiment to finish.")
        args = [str(self.root / "MLX.command"), "--preview"]
        if package := self.calendar_package():
            args += ["--package", str(package)]
        try:
            result = subprocess.run(args, cwd=self.root, text=True, input=prompt.strip(),
                                    capture_output=True, timeout=120)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("Calendar comparison timed out.") from exc
        if result.returncode:
            detail = result.stderr.strip().splitlines()
            raise ValueError(detail[-1][:300] if detail else "Calendar comparison failed.")
        return json.loads(result.stdout)

    def stop(self):
        if self.child is None or self.child.poll() is not None:
            raise ValueError("No benchmark started by this window is running.")
        self.child.terminate()
        return self.status()

    def status(self):
        # Keep the last run of each kind visible after the app is reopened.
        from fcntl import LOCK_EX, LOCK_NB, flock

        if self.child:
            self.child.poll()
        paths = [p for p in self.runs.glob("mlx-studio-*-*") if p.is_dir() and not p.is_symlink()]
        paths.sort(key=lambda p: p.stat().st_mtime_ns, reverse=True)
        locked = False
        if paths and (self.runs / ".studio-mlx.lock").is_file():
            with (self.runs / ".studio-mlx.lock").open("r") as lock:
                try:
                    flock(lock, LOCK_EX | LOCK_NB)
                except BlockingIOError:
                    locked = True
        latest = {}
        for path in paths:
            name = path.name.split("-")[2]
            if name not in TASKS or name in latest:
                continue
            own = path == self.folder and self.child.poll() is None
            running = own or (locked and path == paths[0])
            latest[name] = self._summary(path, name, running, own)
        return {"jobs": latest, "available": [task for task in TASKS if self.available(task)]}

    def available(self, task):
        try:
            self._options(task)
            return (self.root / "MLX.command").is_file()
        except ValueError:
            return False

    def _summary(self, path, task, running, own):
        info = {"running": running, "can_stop": own, "folder": str(path.relative_to(self.root))}
        try:
            with (path / "run.log").open("rb") as log:
                log.seek(max(0, log.seek(0, 2) - 4096))
                lines = log.read().decode(errors="replace").strip().splitlines()
            message = lines[-1][:240] if lines else "Starting MLX…"
            if running:
                return dict(info, message=message)
            report = path / "experiment/report.json"
            if not report.is_file():
                return dict(info, failed=True, message=message if lines else "Stopped before completion.")
            data = json.loads(report.read_text())
            if task != "calendar":
                a = data["attachment"]
                if not (a["finite_forward"] and a["matched_tensors"] == 2
                        and a["max_absolute_difference"] == 0 and data["rolled_back"]):
                    raise ValueError
                return dict(info, message="Both tensors matched. Forward pass and rollback passed.")
            result = data["results"]
            scores = [result[k]["exact"] for k in ("base", "three_shot", "adapter", "rollback")]
            if (result["rollback_identical"] is not True or scores[0] != scores[-1]
                    or any(result[k]["cases"] != 48 for k in ("base", "three_shot", "adapter", "rollback"))
                    or any(type(s) is not int or not 0 <= s <= 48 for s in scores)):
                raise ValueError
            return dict(info, scores=scores, message="All 48 original responses were restored.")
        except (OSError, TypeError, ValueError, KeyError):
            return dict(info, failed=True, message="Could not verify this run. Check its log and report.")
