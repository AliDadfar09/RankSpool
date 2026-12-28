"""Predefined checks and paired comparisons for the two-skill experiment."""

import random


def arithmetic():
    """A separate, untrained control. Each correct answer position occurs 12 times."""
    rng = random.Random(812)
    positions = [0, 1, 2] * 12
    rng.shuffle(positions)
    questions = []
    for a, position in enumerate(positions, 1):
        b = rng.randint(1, 12)
        answers = [a + b - 1, a + b + 1]
        rng.shuffle(answers)
        answers.insert(position, a + b)
        choices = "   ".join(f"{letter}) {number}" for letter, number in zip("ABC", answers))
        questions.append((f"What is {a} + {b}?   {choices}", "ABC"[position]))
    return questions


def challenge():
    """Handwritten messages, separate from the templated calendar benchmark."""
    return [
        ("Actually, let's not meet tomorrow. Take that lunch off my calendar.", "cancel"),
        ("My shift changed. Could we do the catch-up at six instead of four?", "move"),
        ("Can you pencil in a new guitar class for Wednesday evening?", "add"),
        ("I'm sick. Please scrap tonight's training session.", "cancel"),
        ("Push the sync back by half an hour, please.", "move"),
        ("Put a dentist visit on my calendar for 10 am on the 12th.", "add"),
        ("Forget Friday's coffee. We're not doing it anymore.", "cancel"),
        ("Keep the client review but bring it forward a day.", "move"),
        ("I need a second appointment next week. Keep my existing one.", "add"),
        ("Don't reschedule the demo, just remove it entirely.", "cancel"),
        ("Leave lunch alone and shift the rehearsal from Tuesday to Thursday.", "move"),
        ("There's no entry for the art fair yet. Could you put one in for Sunday?", "add"),
    ]


def summarize(rows):
    """Do not hide changed answers behind a single accuracy number."""
    if not rows:
        raise ValueError("Missing evaluation cases")
    counts = {}
    for mode in ("base", "calendar", "support", "both", "rollback"):
        correct = [r[mode] == r["expected"] for r in rows]
        old = [r["base"] == r["expected"] for r in rows]
        counts[mode] = {
            "correct": sum(correct),
            "fixed": sum(b and not a for a, b in zip(old, correct)),
            "broken": sum(a and not b for a, b in zip(old, correct)),
            "changed": sum(r["base"] != r[mode] for r in rows),
        }
    if counts["rollback"]["changed"]:
        raise ValueError("A restored answer differs from baseline")
    return counts


def check_combination(tasks):
    """Screen an equal-weight candidate. Never change the user's active selection."""
    flags = []
    for name in ("calendar", "support"):
        scores = tasks[name]["scores"]
        base = scores["base"]["correct"]
        solo_gain = scores[name]["correct"] - base
        if solo_gain <= 0:
            flags.append(f"{name} has no positive solo gain")
        elif 100 * (scores["both"]["correct"] - base) < 95 * solo_gain:
            flags.append(f"{name} retained less than 95% of its solo gain")
    control = tasks["arithmetic"]
    scores = control["scores"]
    if 100 * (scores["base"]["correct"] - scores["both"]["correct"]) > 2 * len(control["rows"]):
        flags.append("arithmetic accuracy declined by more than two percentage points")
    return {"decision": "keep separate" if flags else "candidate for further testing", "flags": flags}
