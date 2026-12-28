"""Audit an existing run from saved predictions. No model or tensor library required."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from rankspool.arithmetic import solve
from rankspool.resolver import from_validation
from .skills_data import SKILLS, cases
from .skills_eval import grade


def read(path):
    return json.loads(path.read_text())


def unwrap(text):
    """For a secondary diagnostic only, allow one complete Markdown JSON fence."""
    match = re.fullmatch(r"`{3}(?:json)?[ \t]*\r?\n(.*?)\r?\n`{3}", text.strip(), re.I | re.S)
    return match[1] if match else text


def compare(folder):
    valid = read(folder / "valid.json")
    policy = read(folder / "policy.json")
    test = read(folder / "test.json")
    if policy != from_validation(valid) or test["split"] != "test":
        raise ValueError("Expected an unchanged validation decision and a test report")
    for key in ("model_id", "packages", "skills", "limits", "prefill"):
        if test[key] != valid[key]:
            raise ValueError(f"Changed experiment field {key}")
    summary = {"decision": policy["decision"], "test": {}, "totals": {}}
    for task in (*SKILLS, "control"):
        data = read(folder / f"test-{task}.json")
        if "confirmation" in valid:
            from .skills_extra import cases as extra_cases
            if test.get("cohort") != "fresh":
                raise ValueError("Expected the independent follow-up")
            rows = extra_cases(task, "fresh")
        else:
            rows = cases(task, "test")
        scores = test["tasks"][task]
        answers = data["answers"]
        if data["cases"] != rows or data["scores"] != scores or scores.keys() != answers.keys():
            raise ValueError("Case or report mismatch")
        for key, outputs in answers.items():
            for case, answer in zip(rows, outputs, strict=True):
                if answer["reason"] == "token_limit":
                    if answer["valid"] or answer["correct"]:
                        raise ValueError("Truncated answer counted")
                    continue
                result = grade(task, case, answer["output"])
                if any(answer[k] != v for k, v in result.items()):
                    raise ValueError(f"Grading mismatch for {task} {key}")
            score = scores[key]
            if (score["cases"] != len(rows)
                    or sum(a["correct"] for a in outputs) != score["correct"]
                    or sum(a["valid"] for a in outputs) != score["valid"]):
                raise ValueError("Recorded totals disagree with predictions")
            if task != "control":
                summary["totals"][key] = summary["totals"].get(key, 0) + score["correct"]
        base = answers["0,0,0"]
        auto = answers["resolved"]
        summary["test"][task] = {
            "fixed": sum(a["correct"] and not b["correct"] for a, b in zip(auto, base)),
            "broken": sum(b["correct"] and not a["correct"] for a, b in zip(auto, base)),
            "same_output": sum(a["output"] == b["output"] for a, b in zip(auto, base)),
            "reasons": dict(Counter(a["reason"] for a in auto)),
        }
        if task == "json":
            summary["json_ignoring_code_fences"] = {
                key: sum(a["reason"] != "token_limit" and
                         grade(task, row, unwrap(a["output"]))["correct"]
                         for row, a in zip(rows, outputs, strict=True))
                for key, outputs in answers.items()
            }
        if task == "math":
            exact = [solve(row["prompt"]) for row in rows]
            summary["separate_calculator"] = {
                "cases": len(rows), "answered": sum(x is not None for x in exact),
                "correct": sum(str(x) == row["target"] for x, row in zip(exact, rows)),
            }
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="directory containing the completed evaluation")
    args = parser.parse_args()
    print(json.dumps(compare(args.folder), indent=2))
