"""Verify the validation-only decision for a replacement math package."""

import math


SCALES = (0.03, 0.06, 0.1, 0.2, 0.4, 0.7, 1.0, 1.25, 1.5, 2.0, 3.0)


def choose(report):
    """Require a strict correct-count gain over the base and incumbent on the same cases."""
    if not isinstance(report, dict) or report.get("split") != "valid":
        raise ValueError("Only math validation scores may choose an adapter")
    scores = report.get("scores")
    if not isinstance(scores, dict) or set(scores) != {"previous", "base", *map(str, SCALES)}:
        raise ValueError("Missing or unexpected calibration condition")
    sizes = set()
    for row in scores.values():
        if not isinstance(row, dict):
            raise ValueError("Missing validation counts")
        count, valid, correct = (row.get(k) for k in ("cases", "valid", "correct"))
        if (any(type(v) is not int for v in (count, valid, correct)) or
                not (0 <= correct <= valid <= count) or not count):
            raise ValueError("Invalid validation counts")
        sizes.add(count)
    if len(sizes) != 1:
        raise ValueError("Unequal validation sizes")
    scale = max(SCALES, key=lambda w: scores[str(w)]["correct"])
    if (type(report.get("scale")) not in (int, float) or not math.isfinite(report["scale"])
            or report["scale"] != scale):
        raise ValueError("Stored math strength disagrees with validation")
    return "candidate" if scores[str(scale)]["correct"] > max(
        scores[k]["correct"] for k in ("previous", "base")) else "previous"
