"""A native Mac window with a local JSON-lines worker. No ports or account required."""
import json
import os
import plistlib
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

from . import discovery, inspection
from .bench import Benchmarks
from .math_phrasing import solve_request
from .package import model_id, verify
from .routing import recognize
from .store import Store, label

ROOT = Path(__file__).resolve().parents[1]
UI = Path(__file__).resolve().parent / "ui"
CHECKOUT = (ROOT / "Skills.command").is_file() and (ROOT / "examples/automatic.py").is_file()
DEFAULT_MODEL = Path.home() / ".lmstudio/models/lmstudio-community/Qwen3-0.6B-MLX-bf16"


def launch(home, build_only=False):
    if sys.platform != "darwin":
        raise ValueError("Studio needs macOS. Open rankspool/ui/index.html for the browser preview.")
    root = ROOT if CHECKOUT else home
    app = root / "RankSpool.app"
    contents = app / "Contents"
    exe = contents / "MacOS/RankSpool"
    config = contents / "Resources/settings.json"
    source = UI / "RankSpool.swift"
    if app.exists() and not config.exists() and exe.exists():
        raise ValueError("A different RankSpool.app already exists here.")
    exe.parent.mkdir(exist_ok=True, parents=True)
    config.parent.mkdir(exist_ok=True, parents=True)
    if not exe.exists() or exe.stat().st_mtime < source.stat().st_mtime:
        print("Building RankSpool with the macOS command line tools…", flush=True)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            tmpfile = Path(tmp) / "RankSpool"
            subprocess.run(["/usr/bin/swiftc", "-module-cache-path", tmp, str(source),
                            "-o", str(tmpfile)], check=True)
            os.replace(tmpfile, exe)
    (contents / "Info.plist").write_bytes(plistlib.dumps({
        "CFBundleName": "RankSpool", "CFBundleExecutable": "RankSpool",
        "CFBundleIdentifier": "local.rankspool.studio", "CFBundlePackageType": "APPL",
        "CFBundleVersion": "1", "NSHighResolutionCapable": True,
    }))
    settings = {key: os.environ[key] for key in
                ("RANKSPOOL_MODEL", "RANKSPOOL_TRIO", "RANKSPOOL_4B_MODEL", "RANKSPOOL_FEED", "RANKSPOOL_KEY")
                if key in os.environ}
    settings.update(python=sys.executable, root=str(root), home=str(home),
                    page=str(UI / "index.html"))
    config.write_text(json.dumps(settings))
    # Swift links a stand-alone binary. Seal the bundle only after its resources exist.
    subprocess.run(["/usr/bin/codesign", "--force", "--sign", "-", str(app)], check=True)
    subprocess.run(["/usr/bin/codesign", "--verify", "--strict", str(app)], check=True)
    if not build_only and subprocess.run(["/usr/bin/open", str(app)]).returncode:
        # LaunchServices may not have registered a brand-new app yet.
        subprocess.run([str(exe)], check=True)
    return str(app)


class Desktop:
    def __init__(self, home, model=None, run=None):
        self.store = Store(home)
        self.bench = Benchmarks(ROOT)
        self.model = Path(model or os.getenv("RANKSPOOL_MODEL", DEFAULT_MODEL)).expanduser().resolve()
        self.run = Path(run or os.getenv("RANKSPOOL_TRIO", "runs/trio-v2")).expanduser()
        self.fingerprint = self.runtime = self.training = None
        self.log = self.store.home / "training.log"

    def ready(self):
        if not CHECKOUT or not self.fingerprint:
            return False
        for name in ("auto/validation.json", "checked/valid.json", "checked/resolved/plan.json"):
            try:
                report = json.loads((self.run / name).read_text())
                if not isinstance(report, dict) or report.get("model_id") != self.fingerprint:
                    return False
            except (OSError, ValueError):
                return False
        return (self.run / "auto/math/skill.json").is_file()

    def cpu_supported(self):
        try:
            config = json.loads((self.model / "config.json").read_text())
            return (isinstance(config, dict) and config.get("model_type") == "qwen3"
                    and not config.get("quantization") and not config.get("quantization_config"))
        except (OSError, ValueError):
            return False

    def state(self):
        state = self.store.inventory()
        warnings = []
        if self.fingerprint is None and self.model.is_dir():
            try:
                self.fingerprint = model_id(self.model)
            except (OSError, ValueError) as exc:
                warnings.append(f"Cannot load the selected model. {exc}")
        history = state["history"].get(self.fingerprint, [])
        entries = {}
        for key, info in state["installed"].items():
            if info["model_id"] == self.fingerprint:
                entries[key] = {"key": key, "installed": True}
        candidates = [self.run / "auto/math", *sorted((self.run / "packages").glob("*"))]
        if CHECKOUT:
            candidates += [ROOT / "runs/transfer/source-package"]
            candidates += [ROOT / "runs/4b-repeat" / name for name in ("calendar", "support", "both")]
            if calendar := self.bench.calendar_package():
                candidates.append(calendar)
        for folder in candidates:
            if not (folder / "skill.json").is_file():
                continue
            try:
                info = verify(folder)
            except (OSError, ValueError) as exc:
                warnings.append(f"Skipped {folder.name}. {exc}")
                continue
            if info["model_id"] == self.fingerprint:
                key = label(info)
                entries.setdefault(key, {"key": key, "path": str(folder), "installed": False})
        return {"model": str(self.model), "id": self.fingerprint, "ready": self.ready(),
                "entries": list(entries.values()), "history": history, "checkout": CHECKOUT,
                "warnings": warnings, "cpu": self.cpu_supported(),
                "can_prepare": CHECKOUT and self.cpu_supported() and not
                (self.run / "auto/validation.json").exists(),
                "registry": bool(os.getenv("RANKSPOOL_FEED") and os.getenv("RANKSPOOL_KEY")),
                "training": self.progress()}

    def progress(self):
        if self.training is None:
            return None
        status = self.training.poll()
        with self.log.open("rb") as f:
            f.seek(max(0, f.seek(0, 2) - 1024))
            lines = f.read().decode(errors="replace").strip().splitlines()
        return {"running": status is None, "failed": bool(status),
                "message": lines[-1][:180] if lines else "Starting training…"}

    def prepare(self):
        if not CHECKOUT or not self.cpu_supported():
            raise ValueError("Select a local unquantized Qwen3 snapshot in the project checkout first.")
        if (self.run / "auto/validation.json").exists():
            raise ValueError("This run already exists. Choose its model or a new RANKSPOOL_TRIO.")
        if self.training is not None and self.training.poll() is None:
            raise ValueError("A training session is in progress.")
        if sys.platform == "darwin" and any(v["running"] for v in self.bench.status()["jobs"].values()):
            raise ValueError("Wait for the MLX benchmark to finish.")
        self.log.parent.mkdir(exist_ok=True, parents=True)
        with self.log.open("w") as f:
            self.training = subprocess.Popen(
                [str(ROOT / "Skills.command"), "--prepare"], cwd=ROOT,
                env={**os.environ, "RANKSPOOL_MODEL": str(self.model), "RANKSPOOL_TRIO": str(self.run)},
                stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT)
        return self.progress()

    def compare(self, prompt, mode):
        if not CHECKOUT:
            raise ValueError("Run Studio.command from the checkout for CPU inference.")
        if not self.model.is_dir():
            raise ValueError("Choose a Qwen3 model in Packages first.")
        if not self.cpu_supported():
            raise ValueError("Use an unquantized Qwen3 model for CPU comparison.")
        if self.fingerprint is None:
            self.fingerprint = model_id(self.model)
        if mode == "auto" and not self.ready():
            raise ValueError("Prepare automatic skills for the selected model first.")
        try:
            from examples.automatic import LIMITS, Runtime, load_session
        except ImportError as exc:
            raise ValueError("Install the CPU dependencies in README.md and reopen Studio.") from exc

        if self.runtime is None:
            self.runtime = Runtime(self.model)
        rt = self.runtime
        route = recognize(prompt)
        if mode == "auto":
            _, updates, keys = load_session(rt, self.run)
            update, name = updates[route.task], keys[route.task]
        elif mode == "active":
            package = self.store.current(self.model)
            if not package:
                raise ValueError("Activate a package first.")
            update, name = rt.load_adapter(package), package.name
        else:
            path = self.store.lookup(mode, self.model)
            update, name = rt.load_adapter(path), path.name
        outputs = rt.generate([rt.answer_prompt(route.task, prompt)],
                              {"base": None, "skill": update}, LIMITS[route.task])
        return {"base": outputs["base"][0], "skill": outputs["skill"][0], "name": name or "Base"}

    def handle(self, data):
        action = data["action"]
        match action:
            case "discover":
                return discovery.search(self.store.home, data["query"], offline=data.get("offline", False))
            case "inspect-repo":
                return inspection.inspect_repo(self.store.home, data["name"], offline=data.get("offline", False))
            case "registry-check":
                from .registry_check import run_check
                return run_check()
            case "bench-status" | "bench-start" | "bench-stop" | "calendar":
                if not CHECKOUT or sys.platform != "darwin":
                    raise ValueError("MLX experiments require a Mac checkout.")
                if action == "calendar":
                    return self.bench.preview(data["prompt"])
                if action == "bench-start":
                    if self.training and self.training.poll() is None:
                        raise ValueError("Wait for skill preparation to finish.")
                    return self.bench.start(data["task"])
                if action == "bench-stop":
                    return self.bench.stop()
                return self.bench.status()
            case "state":
                return self.state()
            case "prepare":
                return self.prepare()
            case "progress":
                return self.progress()
            case "model":
                model = Path(data["path"]).expanduser().resolve()
                self.fingerprint = model_id(model)
                self.model, self.runtime = model, None
            case "route" | "compare":
                prompt = data["prompt"].strip()
                if not 1 <= len(prompt) <= 400:
                    raise ValueError("Enter a prompt of 1–400 characters.")
                route = recognize(prompt)
                result = {"task": route.task, "reason": route.reason,
                          "exact": str(n) if route.task == "math" and
                          (n := solve_request(prompt)) is not None else None}
                if action == "compare":
                    result.update(self.compare(prompt, data["mode"]))
                return result
            case "install":
                self.store.install(Path(data["path"]).expanduser(), self.model)
            case "activate":
                self.store.activate(data["key"], self.model)
            case "rollback":
                self.store.rollback(self.model)
            case "remove":
                self.store.remove(data["key"])
            case "registry" | "fetch":
                from .registry import Client
                client = Client(os.environ["RANKSPOOL_FEED"], Path(os.environ["RANKSPOOL_KEY"]),
                                self.store.home / "registry-cache")
                if action == "registry":
                    return client.list(data.get("offline", False))
                folder = client.fetch(data["key"], data.get("offline", False))
                self.store.install(folder, self.model)
            case _:
                raise ValueError("Unknown desktop action.")
        return self.state()


def respond(engine, line):
    try:
        request = json.loads(line)
        with redirect_stdout(sys.stderr):
            result = engine.handle(request)
        return json.dumps({"result": result}, allow_nan=False)
    except Exception as exc:
        # Isolate a malformed request or optional runtime error from subsequent actions.
        return json.dumps({"error": str(exc)[:400] or type(exc).__name__})


if __name__ == "__main__":
    engine = Desktop(Path(sys.argv[1]))
    for line in sys.stdin:
        print(respond(engine, line), flush=True)
