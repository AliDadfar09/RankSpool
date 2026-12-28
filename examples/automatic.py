"""Live routing and math verification. Inference takes only the request text."""

import argparse
import json
import sys
from pathlib import Path

from rankspool.arithmetic import solve_checked
from rankspool.math_policy import choose
from rankspool.package import verify
from rankspool.plan import select
from rankspool.resolver import from_validation
from rankspool.routing import recognize
from rankspool.store import label
from .measure_skills import LIMIT
from .skills_data import SKILLS
from .skills_runtime import PREFILL, Runtime

LIMITS = {**LIMIT, "unknown": 48}


def read(path):
    return json.loads(path.read_text())


def load_session(runtime, run):
    """Check the frozen three-skill plan and optional math upgrade before any generation."""
    checked = run / "checked"
    valid = read(checked / "valid.json")
    plan = read(checked / "resolved/plan.json")
    names = plan.pop("installed")
    if (from_validation(valid) != plan or valid["model_id"] != runtime.fingerprint
            or valid.get("prefill") != PREFILL or valid.get("limits") != LIMIT):
        raise ValueError("Installed plan no longer matches its validation evidence")
    old, keys = {}, {}
    for task in SKILLS:
        selected = select(checked / "resolved", task, runtime.path)
        old[task] = runtime.load_adapter(selected) if selected else None
        keys[task] = names[task]
    old["unknown"] = old["control"] = None
    keys["unknown"] = None
    new = old.copy()
    upgrade = run / "auto"
    report = read(upgrade / "validation.json")
    policy = choose(report)
    package = upgrade / "math"
    params = read(package / "adapter_config.json")["lora_parameters"]
    if (report["original"] != valid["packages"]["math"] or report["candidate"] != verify(package)
            or report["model_id"] != runtime.fingerprint or report["prefill"] != PREFILL
            or report["candidate"]["model_id"] != runtime.fingerprint
            or params["scale"] != report["scale"]):
        raise ValueError("Math evidence does not match the model or package")
    # Only replace the exact incumbent that participated in the head-to-head test.
    if policy == "candidate" and names["math"] == label(report["original"]):
        new["math"] = runtime.load_adapter(package)
        keys["math"] = label(report["candidate"])
    return old, new, keys


def check_answer(task, text, answer):
    """Return the user-facing answer and the independent check, if one is available."""
    exact = solve_checked(text) if task == "math" else None
    return (answer if exact is None else (str(exact), False)), exact


def generate(runtime, text, adapters, route):
    inputs = [runtime.answer_prompt(route.task, text)]
    return runtime.generate(inputs, {"auto": adapters[route.task]}, LIMITS[route.task])["auto"][0]


def play(model, run):
    print("Loading Qwen3 and verifying the local packages…", flush=True)
    rt = Runtime(model)
    _, adapters, names = load_session(rt, run)
    print("\nRankSpool   /   Automatic selection")
    print("Type a question, or enter Q to quit. Use /math, /python or /json to override.")
    print("Try  3 * (12 - 4)    or    Solve 3x + 7 = 31")
    print("     Write Python solve(x) for x times 3 plus 5.")
    print("     Change my order from 8 mugs to 4. Return item and qty as JSON.")
    print("Code is shown as text. No orders are placed.")
    while True:
        try:
            text = input("\nAsk  ›  ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if text.lower() in ("q", "quit", "exit"):
            return
        if not text or len(text) > 400:
            print("Enter a question of 1–400 characters.")
            continue
        first, _, rest = text.partition(" ")
        if first in ("/math", "/python", "/json", "/base"):
            from rankspool.routing import Route
            if not rest.strip():
                print("Add your question after the override.")
                continue
            text = rest.strip()
            route = Route("unknown" if first == "/base" else first[1:], "manual selection")
        else:
            route = recognize(text)
        print("  Selected  ", names[route.task] or "base Qwen3", " · ", route.reason)
        raw = generate(rt, text, adapters, route)
        (answer, capped), exact = check_answer(route.task, text, raw)
        if exact is not None:
            print("  Model     ", repr(raw[0]), "(cut short)" if raw[1] else "")
            print("  Verified  ", answer, " (exact calculation)")
        else:
            print("  Model     ", repr(answer), "(cut short)" if capped else "")
            if route.task == "math":
                print("  No independent check was available.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    try:
        play(args.model, args.run)
    except (KeyError, OSError, ValueError) as exc:
        sys.exit(f"Could not open the local run: {exc}")
