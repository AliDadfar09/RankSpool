"""Freeze the local setup, route text first, then generate labelled comparisons and grade."""

import argparse
import hashlib
import json
import time
from collections import defaultdict
from pathlib import Path

from rankspool.routing import recognize
from .automatic import LIMITS, check_answer, load_session
from .measure_skills import write
from .route_scores import summary
from .skills_runtime import Runtime

ROOT = Path(__file__).resolve().parents[1]


def fingerprints(dataset):
    paths = ("rankspool/routing.py", "rankspool/arithmetic.py", "rankspool/math_phrasing.py", "rankspool/math_policy.py",
             "examples/automatic.py", "examples/math_practice.py", "examples/upgrade_math.py",
             "examples/skills_runtime.py", f"examples/routing_{dataset}.py", "examples/skills_eval.py",
             "examples/measure_routing.py", "examples/route_scores.py")
    return {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in paths}


def infer(runtime, texts, tasks, previous, upgraded, batch=16):
    """No answer keys or gold annotations enter the automatic pass."""
    groups = defaultdict(list)
    results = [None] * len(texts)
    for i, task in enumerate(tasks):
        groups[task].append(i)
    for task, indices in groups.items():
        variants = {"base": None, "previous": previous[task], "upgraded": upgraded[task]}
        for start in range(0, len(indices), batch):
            selected = indices[start:start+batch]
            prompts = [runtime.answer_prompt(task, texts[i]) for i in selected]
            predictions = runtime.generate(prompts, variants, LIMITS[task])
            for j, index in enumerate(selected):
                results[index] = {name: values[j] for name, values in predictions.items()}
            print(task, min(start + batch, len(indices)), "/", len(indices), flush=True)
    return results


def compare(runtime, prompts, previous, upgraded):
    texts = [row["prompt"] for row in prompts]
    routes = [recognize(text) for text in texts]
    predictions = infer(runtime, texts, [r.task for r in routes], previous, upgraded)
    answers = [check_answer(route.task, text, pred["upgraded"])
               for route, text, pred in zip(routes, texts, predictions, strict=True)]
    # Reuse identical model calls. Only the labelled reference conditions may use gold tasks.
    expected = ["unknown" if r["task"] == "control" else r["task"] for r in prompts]
    missing = [i for i, route in enumerate(routes) if route.task != expected[i]]
    print("Additional labelled comparisons", len(missing), flush=True)
    labelled = dict(zip(missing, infer(runtime, [texts[i] for i in missing],
                        [expected[i] for i in missing], previous, upgraded), strict=True))
    records = []
    for i, (row, route, pred) in enumerate(zip(prompts, routes, predictions, strict=True)):
        gold = labelled.get(i, pred)
        checked, exact = answers[i]
        records.append({**row, "prediction": route.task, "reason": route.reason,
                        "answers": {**gold, "auto_previous": pred["previous"],
                                    "auto": pred["upgraded"], "checked": checked}, "exact": exact})
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("model", "run", "output"):
        parser.add_argument("--" + arg, type=Path, required=True)
    parser.add_argument("--dataset", choices=("holdout", "replication"), default="replication")
    args = parser.parse_args()
    if args.dataset == "replication":
        from .routing_replication import cases
    else:
        from .routing_holdout import cases
    rt = Runtime(args.model)
    previous, upgraded, keys = load_session(rt, args.run)
    args.output.mkdir(parents=True, exist_ok=False)
    inputs = cases()
    frozen = {"model_id": rt.fingerprint, "tasks": keys, "dataset": args.dataset, "files": fingerprints(args.dataset),
              "limits": LIMITS, "split": "test", "cases": len(inputs)}
    write(args.output / "frozen.json", frozen)
    started = time.monotonic()
    records = compare(rt, inputs, previous, upgraded)
    if fingerprints(args.dataset) != frozen["files"]:
        raise ValueError("A benchmark component changed during testing")
    write(args.output / "answers.json", records)
    result = summary(records)
    result["seconds"] = round(time.monotonic() - started, 2)
    write(args.output / "summary.json", result)
    print(json.dumps({k: result[k] for k in ("routes", "skills", "checker", "seconds")}, indent=2))


if __name__ == "__main__":
    main()
