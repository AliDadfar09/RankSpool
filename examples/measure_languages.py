"""Evaluate short multilingual requests locally, with optional Qwen generation.

Inputs and model generations stay in memory. Output consists of aggregate counts,
code fingerprints and row numbers. No user text is copied into the report.
"""

import argparse
import hashlib
import json
import re
import time
from collections import Counter
from pathlib import Path

from rankspool.math_phrasing import solve_request
from rankspool.routing import recognize

from .route_scores import summary
from .skills_eval import grade

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = Path(__file__).with_name("language_cases.jsonl")
TASKS = ("math", "python", "json", "unknown")


def load_cases(path):
    """One independently labelled request per line. Refuse invalid references."""
    rows, seen = [], set()
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            try:
                if len(line) > 4096:
                    raise ValueError
                row = json.loads(line)
                if not isinstance(row, dict) or set(row) != {"language", "prompt", "task", "target"}:
                    raise ValueError
                lang, prompt, task, target = (row[k] for k in ("language", "prompt", "task", "target"))
                if (not isinstance(lang, str) or not re.fullmatch("[a-z]{2,3}", lang)
                        or not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= len(prompt) <= 400
                        or "\x00" in prompt or task not in TASKS):
                    raise ValueError
                key = " ".join(prompt.casefold().split())
                if key in seen:
                    raise ValueError
                seen.add(key)
                if task == "unknown":
                    if target is not None:
                        raise ValueError
                else:
                    if not isinstance(target, str) or not grade(task, row, target)["correct"]:
                        raise ValueError
                    if task == "json":
                        obj = json.loads(target)
                        if (set(obj) != {"item", "qty"} or type(obj["qty"]) is not int
                                or not isinstance(obj["item"], str)):
                            raise ValueError
            except (ValueError, TypeError, AttributeError, RecursionError):
                raise ValueError(f"Invalid or duplicate labelled request on line {number}") from None
            rows.append(dict(row, kind=lang))
    if not rows:
        raise ValueError("Expected at least one labelled request")
    return rows


def route_report(rows):
    routes, checked = [], []
    for row in rows:
        prompt = row["prompt"]
        route = recognize(prompt)
        routes.append(route.task)
        checked.append(solve_request(prompt) if route.task == "math" else None)
    wrong = [i for i, (row, route) in enumerate(zip(rows, routes, strict=True), 1)
             if row["task"] != route]
    bad_checks = [i for i, (row, exact) in enumerate(zip(rows, checked, strict=True), 1)
                  if exact is not None and (row["task"] != "math" or exact != int(row["target"]))]
    confusion = {task: dict(Counter(route for row, route in zip(rows, routes, strict=True)
                                    if row["task"] == task)) for task in TASKS}
    return {"cases": len(rows), "correct": len(rows) - len(wrong), "confusion": confusion,
            "missed_rows": wrong, "checked": sum(n is not None for n in checked),
            "wrong_checks": bad_checks}


def fingerprints(source):
    paths = ("rankspool/routing.py", "rankspool/arithmetic.py", "rankspool/math_phrasing.py",
             "rankspool/math_policy.py", "examples/automatic.py", "examples/measure_routing.py",
             "examples/measure_languages.py", "examples/skills_runtime.py", "examples/skills_eval.py",
             "examples/route_scores.py")
    return {name: hashlib.sha256(path.read_bytes()).hexdigest()
            for name, path in [("requests", source), *((p, ROOT / p) for p in paths)]}


def evaluate(source, *, model=None, run=None):
    frozen = fingerprints(source)
    rows = load_cases(source)
    report = {"files": frozen, "routes": route_report(rows), "languages": {}}
    for lang in sorted({row["language"] for row in rows}):
        group = [row for row in rows if row["language"] == lang]
        scores = route_report(group)
        # Only missed_rows in the aggregate uses the input file's line numbers.
        scores.pop("missed_rows")
        scores["wrong_checks"] = len(scores["wrong_checks"])
        report["languages"][lang] = scores
    if model is not None:
        from .automatic import Runtime, load_session
        from .measure_routing import compare
        runtime = Runtime(model)
        previous, upgraded, keys = load_session(runtime, run)
        start = time.monotonic()
        measured = summary(compare(runtime, rows, previous, upgraded))
        report.update(model_id=runtime.fingerprint, packages=keys, skills=measured["skills"],
                      checker=measured["checker"], seconds=round(time.monotonic() - start, 2))
        report["tasks"] = {name: scores for name, scores in measured["tasks"].items()
                           if name != "control"}
    if frozen != fingerprints(source):
        raise ValueError("An input changed during evaluation")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=DEFAULT, help="Labelled JSON Lines file")
    parser.add_argument("--model", type=Path, help="Local unquantized Qwen3 snapshot")
    parser.add_argument("--run", type=Path, help="Completed Skills.command run")
    parser.add_argument("--output", type=Path, help="New aggregate JSON file")
    args = parser.parse_args()
    if bool(args.model) != bool(args.run):
        parser.error("Pass --model and --run together")
    if args.output and args.output.exists():
        parser.error("Choose a new output path")
    report = evaluate(args.cases, model=args.model, run=args.run)
    if args.output:
        with args.output.open("x", encoding="utf-8") as out:
            json.dump(report, out, indent=2)
            out.write("\n")
    print(json.dumps({k: report[k] for k in ("routes", "languages", "skills", "checker", "seconds")
                      if k in report}, indent=2))


if __name__ == "__main__":
    main()
