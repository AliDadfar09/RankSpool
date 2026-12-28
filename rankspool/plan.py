"""Turn a frozen validation decision into a portable set of local packages."""

import json
import math
import tempfile
from pathlib import Path

from .compose import compose
from .package import model_id, verify
from .resolver import from_validation
from .store import Store, label


def build(report: dict, model: Path, packages: Path, output: Path) -> dict:
    """Install the selected weights into a fresh, isolated store. Never edit the user's store."""
    decision = from_validation(report)
    if model_id(model) != decision["model_id"]:
        raise ValueError("Validation model differs from this base")
    for name in decision["skills"]:
        if verify(packages / name) != decision["packages"][name]:
            raise ValueError(f"{name} package changed since validation")
    if output.exists() or output.is_symlink():
        raise ValueError("Choose a fresh output directory")
    if any(output.resolve().is_relative_to(p.resolve()) for p in (packages, model)):
        raise ValueError("Keep the new store outside the model and package directories")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        tmp = Path(folder)
        target = tmp / "plan"
        target.mkdir()
        store = Store(target)
        installed = {}
        for route in decision["routes"].values():
            vector = tuple(route)
            if vector in installed:
                continue
            selected = [(packages / skill, w) for skill, w in zip(
                decision["skills"], vector, strict=True) if w]
            if not selected:
                installed[vector] = None
                continue
            current, factor = selected[0]
            if len(selected) == 1 and factor != 1:
                raise ValueError("Unexpected scaled solo route")
            for index, (other, weight) in enumerate(selected[1:], 1):
                candidate = tmp / f"merge-{len(installed)}-{index}"
                compose(current, other, model, candidate, "resolved-skills", "0.1.0",
                        (factor, weight))
                current, factor = candidate, 1.0
            installed[vector] = store.install(current, model)
        decision["installed"] = {task: installed[tuple(route)]
                                 for task, route in decision["routes"].items()}
        (target / "plan.json").write_text(json.dumps(decision, indent=2, allow_nan=False) + "\n")
        target.rename(output)
    return decision


_SKILLS = ("math", "python", "json")
_TASKS = (*_SKILLS, "control")


def _check_routes(plan):
    """Reconstruct the expected map from the frozen policy before using its keys."""
    if plan["skills"] != list(_SKILLS) or set(plan["packages"]) != set(_SKILLS):
        raise ValueError("Unexpected plan skills")
    zero = [0] * len(_SKILLS)
    mode = plan["decision"]
    if mode in ("accept", "reweight"):
        weights = plan["weights"]
        if (not isinstance(weights, list) or len(weights) != len(_SKILLS)
                or any(type(w) not in (int, float) or not math.isfinite(w) for w in weights)
                or sum(w != 0 for w in weights) < 2
                or (mode == "accept") != (weights == [1] * len(_SKILLS))):
            raise ValueError("Invalid combination")
        routes = dict.fromkeys(_TASKS, weights)
        keys = dict.fromkeys(_TASKS, "resolved-skills@0.1.0")
    elif mode in ("separate", "base"):
        routes = dict.fromkeys(_TASKS, zero)
        keys = dict.fromkeys(_TASKS)
        if mode == "separate":
            for i, skill in enumerate(_SKILLS):
                if plan["solo_gains"][skill] > 0:
                    routes[skill] = [int(i == j) for j in range(len(_SKILLS))]
                    keys[skill] = label(plan["packages"][skill])
    else:
        raise ValueError("Unknown plan decision")
    if routes != plan["routes"] or keys != plan["installed"]:
        raise ValueError("Plan routes disagree with the selected packages")


def select(folder: Path, task: str, model: Path) -> Path | None:
    """Check the selected package and base before use. Unrecognized tasks keep the base."""
    plan = json.loads((folder / "plan.json").read_text())
    if not isinstance(plan, dict) or model_id(model) != plan.get("model_id"):
        raise ValueError("Plan is pinned to a different model")
    if task not in _TASKS:
        return None
    try:
        _check_routes(plan)
    except (KeyError, TypeError, OverflowError) as exc:
        raise ValueError("Invalid plan structure") from exc
    key = plan["installed"][task]
    if key is None:
        return None
    path = Store(folder).lookup(key, model)
    if plan["decision"] == "separate" and verify(path) != plan["packages"][task]:
        raise ValueError("Installed package differs from the validated source")
    return path
