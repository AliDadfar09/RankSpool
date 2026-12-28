"""Measure generated answers and freeze the automatic choice before the test run."""

import argparse
import json
import time
from itertools import product
from pathlib import Path

from rankspool.package import verify
from rankspool.resolver import from_validation
from rankspool.plan import build, select
from .skills_data import SKILLS, cases
from .skills_eval import grade
from .skills_runtime import PREFILL, Runtime, weighted

TASKS = (*SKILLS, "control")
LIMIT = {"math": 12, "python": 32, "json": 28, "control": 12}
BINARY = tuple(product((0, 1), repeat=3))
GRID = BINARY + tuple(v for v in product((0.5, 1), repeat=3) if v not in BINARY)
GRID += ((0.25, 1, 1), (1, 0.25, 1), (1, 1, 0.25), (0.25, 0.25, 0.25))


def tag(vector):
    return ",".join(f"{n:g}" for n in vector)


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


def measure(runtime, task, rows, variants, batch=24):
    """Pass prompts only to inference. Compare with references after decoding."""
    answers = {key: [] for key in variants}
    for start in range(0, len(rows), batch):
        section = rows[start:start+batch]
        prompts = [runtime.answer_prompt(task, row["prompt"]) for row in section]
        predictions = runtime.generate(prompts, variants, LIMIT[task])
        for key, batch_outputs in predictions.items():
            for case, (text, capped) in zip(section, batch_outputs, strict=True):
                result = ({"valid": False, "correct": False, "reason": "token_limit"}
                          if capped else grade(task, case, text))
                answers[key].append({"output": text, **result})
        print(f"{task} {min(start+batch,len(rows))}/{len(rows)}", flush=True)
    return answers


def score(rows, answers):
    if not rows or len(rows) != len(answers):
        raise ValueError("Incomplete predictions")
    by_kind = {}
    for row, result in zip(rows, answers, strict=True):
        subtotal = by_kind.setdefault(row["kind"], {"cases": 0, "correct": 0})
        subtotal["cases"] += 1
        subtotal["correct"] += int(result["correct"])
    return {"cases": len(answers), "correct": sum(a["correct"] for a in answers),
            "valid": sum(a["valid"] for a in answers),
            "capped": sum(a["reason"] == "token_limit" for a in answers), "kinds": by_kind}


def load_sources(runtime, run):
    packages = [run / "packages" / task for task in SKILLS]
    adapters = [runtime.load_adapter(path) for path in packages]
    return adapters, {task: verify(path) for task, path in zip(SKILLS, packages, strict=True)}


def evaluate(runtime, run, split, output, vectors, policy=None, *, cohort="primary"):
    if cohort == "primary":
        make_cases = cases
    else:
        from .skills_extra import cases as make_cases
    adapters, sources = load_sources(runtime, run)
    report = {"split": split, "cohort": cohort, "model_id": runtime.fingerprint, "skills": list(SKILLS),
              "packages": sources, "prefill": PREFILL, "limits": LIMIT, "tasks": {}}
    started = time.monotonic()
    for task in TASKS:
        rows = make_cases(task, split if cohort == "primary" else cohort)
        variants = {tag(v): weighted(adapters, v) for v in vectors}
        if policy is not None:
            route = policy["routes"][task]
            selected = select(output/"resolved", task, runtime.path)
            actual = runtime.load_adapter(selected) if selected else None
            expected = weighted(adapters, route)
            if ((actual is None) != (expected is None) or
                    (actual is not None and not all((x == y).all() for x,y in zip(actual,expected)))):
                raise ValueError("Installed update differs from the frozen selection")
            if "confirmation" in policy:
                before = policy["confirmation"]["proposed_routes"][task]
                variants["proposal"] = weighted(adapters, before)
            variants["resolved"] = actual
        answers = measure(runtime, task, rows, variants)
        scores = {key: score(rows, result) for key, result in answers.items()}
        print(task, {k: s["correct"] for k, s in scores.items()}, flush=True)
        partial = {"scores": scores, "cases": rows, "answers": answers}
        write(output / f"{split}-{task}.json", partial)
        report["tasks"][task] = scores
    report["seconds"] = round(time.monotonic() - started, 1)
    write(output / f"{split}.json", report)
    return report


def validate(runtime, run, output):
    output.mkdir(exist_ok=False, parents=True)
    report = evaluate(runtime, run, "valid", output, GRID)
    decision = from_validation(report)
    write(output / "policy.json", decision)
    print("Decision", decision["decision"], decision["routes"], decision["conflicts"], flush=True)


def confirm(runtime, run, output):
    """Only validation data reaches the second screen. Never retune on test cases."""
    report = json.loads((run / "eval/valid.json").read_text())
    if (report.get("prefill") != PREFILL or report.get("limits") != LIMIT
            or report.get("cohort", "primary") != "primary" or "confirmation" in report
            or report["packages"] != load_sources(runtime, run)[1]):
        raise ValueError("Expected the original validation report for these packages")
    report["cohort"] = "primary"
    first = from_validation(report)
    if first != json.loads((run / "eval/policy.json").read_text()):
        raise ValueError("Original decision has changed")
    output.mkdir(exist_ok=False, parents=True)
    check = output / "check"
    check.mkdir()
    vectors = BINARY
    if first["weights"] is not None and tuple(first["weights"]) not in vectors:
        vectors += (tuple(first["weights"]),)
    report["confirmation"] = evaluate(runtime, run, "valid", check, vectors, cohort="check")
    decision = from_validation(report)
    write(output / "valid.json", report)
    write(output / "policy.json", decision)
    print("Confirmed decision", decision["decision"], decision["routes"], decision["confirmation"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["validate", "confirm", "test"])
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rt = Runtime(args.model)
    if args.mode == "validate":
        validate(rt, args.run, args.output)
    elif args.mode == "confirm":
        confirm(rt, args.run, args.output)
    else:
        policy = json.loads((args.output / "policy.json").read_text())
        if policy["model_id"] != rt.fingerprint or policy["packages"] != load_sources(rt, args.run)[1]:
            raise ValueError("The model or a package changed after validation")
        if (args.output / "test.json").exists():
            raise ValueError("This experiment already has a test result")
        report = json.loads((args.output / "valid.json").read_text())
        if report.get("prefill") != PREFILL or report.get("limits") != LIMIT:
            raise ValueError("Prompt or generation limits changed since validation")
        if policy != from_validation(report):
            raise ValueError("The policy no longer matches validation")
        if not (args.output / "resolved").exists():
            build(report, rt.path, args.run/"packages", args.output/"resolved")
        evaluate(rt, args.run, "test", args.output, BINARY, policy,
                 cohort="fresh" if "confirmation" in report else "primary")
