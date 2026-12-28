"""Replay the route and answer counts without any machine learning dependencies."""

from collections import Counter

from .skills_data import SKILLS
from .skills_eval import grade

COLUMNS = ("base", "previous", "upgraded", "auto_previous", "auto", "checked")


def graded(row, key):
    text, capped = row["answers"][key]
    if capped:
        return False
    return grade(row["task"], row, text)["correct"]


def breakdown(rows):
    """Count a wrong route as delivered, without rescuing it with a task label."""
    correct = {key: [graded(r, key) for r in rows] for key in COLUMNS}
    delta = {}
    for left, right in [("previous", "upgraded"), ("upgraded", "auto"),
                        ("auto", "checked"), ("previous", "checked")]:
        pairs = Counter(zip(correct[left], correct[right], strict=True))
        delta[f"{left}_to_{right}"] = {"fixed": pairs[False, True], "lost": pairs[True, False]}
    return {"cases": len(rows), "correct": {k: sum(v) for k, v in correct.items()},
            "exact_checks": sum(r["exact"] is not None for r in rows), "changes": delta}


def summary(records):
    table = {}
    for task in (*SKILLS, "control", "unknown"):
        selected = [r for r in records if r["task"] == task]
        table[task] = dict(Counter(r["prediction"] for r in selected))
    matches = sum(r["prediction"] == ("unknown" if r["task"] == "control" else r["task"])
                  for r in records)
    skills = [r for r in records if r["task"] in SKILLS]
    by_task = {}
    for task in (*SKILLS, "control"):
        rows = [r for r in records if r["task"] == task]
        by_task[task] = breakdown(rows)
        by_task[task]["kinds"] = {
            kind: breakdown([r for r in rows if r["kind"] == kind])
            for kind in sorted({r["kind"] for r in rows})}
    checks = [r for r in records if r["exact"] is not None]
    return {"routes": {"cases": len(records), "correct": matches, "confusion": table},
            "skills": breakdown(skills), "tasks": by_task,
            "checker": {"applied": len(checks), "right": sum(
                r["task"] == "math" and str(r["exact"]) == str(r["target"]) for r in checks)}}
