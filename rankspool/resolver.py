"""Choose among measured LoRA combinations using validation accuracies only."""

import math
import sys


def _fraction(value):
    return type(value) in (float, int) and 0 <= value <= 1


def resolve(skills: tuple[str, ...], candidates: dict[tuple[float, ...], dict[str, float]],
            *, retention=0.95, max_control_loss=0.02) -> dict:
    """Return a JSON-ready policy without installing or activating any package.

    Each vector follows the order of skills. Include the base, each solo and the
    full sum. Pass only validation accuracies on identical cases. Freeze this
    result before scoring the test set. The fallback assumes a known task.
    """
    if (not isinstance(skills, (tuple, list)) or len(skills) < 2
            or any(not isinstance(k, str) or not k.strip() or k == "control" for k in skills)
            or len(set(skills)) != len(skills)):
        raise ValueError("Provide at least two unique skill names distinct from control")
    if not (_fraction(retention) and _fraction(max_control_loss)):
        raise ValueError("Retention and maximum control loss must be in [0, 1]")
    if not isinstance(candidates, dict):
        raise ValueError("Expected a mapping from weight tuples to validation scores")

    tasks = (*skills, "control")
    n = len(skills)
    zero, full = (0.,) * n, (1.,) * n
    singles = {task: tuple(float(i == j) for j in range(n)) for i, task in enumerate(skills)}
    for vector, scores in candidates.items():
        if (not isinstance(vector, tuple) or len(vector) != n
                or any(type(w) not in (float, int) or abs(w) > sys.float_info.max
                       or w != w for w in vector)):
            raise ValueError(f"Expected {n} finite weights per candidate")
        if (not isinstance(scores, dict) or set(scores) != set(tasks)
                or not all(_fraction(v) for v in scores.values())):
            raise ValueError(f"Expected one score in [0, 1] for each of {tasks}")
    for required in (zero, *singles.values(), full):
        if required not in candidates:
            raise ValueError(f"Missing required validation scores for {required}")

    base = candidates[zero]
    gains = {k: candidates[singles[k]][k] - base[k] for k in skills}
    floors = {k: base[k] + retention * max(0., gains[k]) for k in skills}
    floors["control"] = max(0., base["control"] - max_control_loss)
    diagnostics = []
    eligible = []
    for vector, scores in sorted(candidates.items()):
        if sum(w != 0 for w in vector) < 2:
            continue
        flags = []
        for k in skills:
            if scores[k] < base[k]:
                flags.append(f"{k} fell below the base score")
            elif scores[k] + 1e-12 < floors[k]:
                flags.append(f"{k} kept less than {retention:.2%} of its solo gain")
        if scores["control"] + 1e-12 < floors["control"]:
            flags.append("control loss exceeded the limit")
        if not any(scores[k] > base[k] for k in skills):
            flags.append("no improvement over baseline on any skill")
        diagnostics.append({"weights": list(vector), "conflicts": flags})
        if vector == full:
            conflicts = flags
        if not flags:
            eligible.append(vector)

    def quality(vector):
        # Among valid alternatives protect the weakest margin first. Sorting
        # candidates up front makes exact ties independent of insertion order.
        scores = candidates[vector]
        return (min(scores[k] - floors[k] for k in skills),
                math.fsum(scores[k] for k in skills), scores["control"],
                -max(abs(w) for w in vector))

    if eligible:
        chosen = full if full in eligible else max(eligible, key=quality)
        decision = "accept" if chosen == full else "reweight"
        routes = {k: list(chosen) for k in tasks}
        weights = list(chosen)
    else:
        routes = {k: list(singles[k] if gains[k] > 0 else zero) for k in skills}
        routes["control"] = list(zero)
        decision = "separate" if any(g > 0 for g in gains.values()) else "base"
        weights = None if decision == "separate" else list(zero)
    return {"skills": list(skills), "decision": decision, "weights": weights, "routes": routes,
            "retention": retention, "max_control_loss": max_control_loss,
            "solo_gains": gains, "thresholds": floors, "conflicts": conflicts,
            "diagnostics": diagnostics}


def _single_pass(report: dict) -> dict:
    """Freeze a three-skill policy from one validation report before testing.

    Each task may have a different sample size, but its candidates must cover
    the same number of cases. Candidate keys follow the report's skill order.
    """
    skills = ("math", "python", "json")
    if not isinstance(report, dict) or report.get("split") != "valid":
        raise ValueError("Only validation scores can select a policy")
    if report.get("skills") != list(skills):
        raise ValueError("Expected ordered skills math, python, json")
    model, packages = report.get("model_id"), report.get("packages")
    if (not isinstance(model, str) or not model or not isinstance(packages, dict)
            or set(packages) != set(skills)
            or any(not isinstance(p, dict) or p.get("model_id") != model
                   for p in packages.values())):
        raise ValueError("Missing or mismatched model and package identities")
    tasks = report.get("tasks")
    if not isinstance(tasks, dict) or set(tasks) != {*skills, "control"}:
        raise ValueError("Expected validation data for all three skills and control")

    scores = {}
    vectors = {}
    for task, variants in tasks.items():
        if not isinstance(variants, dict) or not variants:
            raise ValueError(f"Missing candidate scores for {task}")
        if not vectors:
            for tag in variants:
                if not isinstance(tag, str):
                    raise ValueError("Expected a comma-separated vector")
                vector = tuple(float(part) for part in tag.split(","))
                if len(vector) != 3 or not all(map(math.isfinite, vector)) or vector in scores:
                    raise ValueError(f"Invalid or repeated weight vector {tag}")
                vectors[tag] = vector
                scores[vector] = {}
        elif variants.keys() != vectors.keys():
            raise ValueError("Every task must have the same candidates")
        count = None
        for tag, row in variants.items():
            if not isinstance(row, dict):
                raise ValueError(f"Invalid score for {task} at {tag}")
            cases, correct = row.get("cases"), row.get("correct")
            valid, capped = row.get("valid", cases), row.get("capped", 0)
            if (any(type(x) is not int for x in (cases, correct, valid, capped))
                    or cases < 1 or not 0 <= correct <= valid <= cases
                    or not 0 <= capped <= cases - valid):
                raise ValueError(f"Invalid counts for {task} at {tag}")
            if count is not None and count != cases:
                raise ValueError(f"Unequal validation sizes for {task}")
            count = cases
            scores[vectors[tag]][task] = correct / cases

    policy = resolve(skills, scores)
    policy.update(model_id=model, packages=packages)
    return policy


def from_validation(report: dict) -> dict:
    """Screen the initial winner on a second validation set when supplied.

    The extra set can veto the proposed merge. Never use it to search for a new
    blend. A per-task fallback needs a gain on one set and no loss on either.
    Single-pass reports remain replayable for comparison.
    """
    initial = _single_pass(report)
    if "confirmation" not in report:
        return initial
    extra = report["confirmation"]
    if (not isinstance(extra, dict) or "confirmation" in extra or extra.get("cohort") != "check"
            or report.get("cohort") != "primary"
            or any(extra.get(k) != report.get(k) for k in
                   ("model_id", "packages", "skills", "prefill", "limits"))):
        raise ValueError("Expected a matching second validation set")
    check = _single_pass(extra)
    weights = initial["weights"]
    flags = []
    if initial["decision"] in {"accept", "reweight"}:
        chosen = next((row for row in check["diagnostics"] if row["weights"] == weights), None)
        if chosen is None:
            raise ValueError("Proposed weights were never checked")
        flags = chosen["conflicts"]
    result = {**initial, "confirmation": {
        "proposed_routes": initial["routes"],
        "proposal": initial["decision"], "proposed_weights": weights, "conflicts": flags,
        "initial_gains": initial["solo_gains"], "check_gains": check["solo_gains"],
        "thresholds": check["thresholds"]}}
    if not flags and initial["decision"] in {"accept", "reweight"}:
        return result
    skills = initial["skills"]
    zero = [0.] * len(skills)
    routes = {"control": zero}
    gains = {}
    for i, name in enumerate(skills):
        a, b = initial["solo_gains"][name], check["solo_gains"][name]
        gains[name] = min(a, b) if min(a, b) < 0 else (a + b) / 2
        routes[name] = [float(i == j) for j in range(len(skills))] if gains[name] > 0 else zero
    separate = any(g > 0 for g in gains.values())
    result.update(decision="separate" if separate else "base", routes=routes, solo_gains=gains,
                  weights=None if separate else zero)
    return result
