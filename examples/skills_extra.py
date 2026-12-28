"""Two deterministic, answer-disjoint holdouts for the same short generation tasks."""

import json
import random
from itertools import combinations_with_replacement, product

from .skills_data import cases as original


def _used(skill):
    return {r["target"] for split in ("train", "valid", "test") for r in original(skill, split)}


def _math(fresh):
    # The original splits exhaust every answer from -20 to 37. Keep one operation
    # and exact divisions, but allow larger operands to avoid recycling answers.
    rng = random.Random("holdout-numbers")
    used = {int(t) for t in _used("math")}
    positives = [n for n in range(1, 140) if n not in used][:48]
    negatives = [n for n in range(-1, -60, -1) if n not in used][:24]
    products = {a*b: (a, b) for a, b in combinations_with_replacement(range(2, 24), 2)
                if a*b >= 140 and a*b not in used}
    rng.shuffle(positives)
    rng.shuffle(negatives)
    multiples = rng.sample(list(products), 24)
    prompts = (("How much is {}? Reply with the number.", "What value of x makes {} true?")
               if fresh else ("Work out {}. Just the number.", "I need the value of x in {}."))
    for i in range(96):
        op = "+-*/"[(i // 2) % 4]
        if op == "+":
            n = positives.pop()
            b = rng.randint(n // 3, 2 * n // 3)
            a = n - b
        elif op == "-":
            n = negatives.pop()
            a = rng.randint(3, 19)
            b = a - n
        elif op == "*":
            n = multiples.pop()
            a, b = products[n]
        else:
            n = positives.pop()
            b = rng.randint(2, min(7, 529 // n))
            a = n * b
        if (i >= 32) != fresh:
            continue
        if i % 2:
            inverse = {"+": "-", "-": "+", "*": "/", "/": "*"}[op]
            yield "algebra", prompts[1].format(f"x {inverse} {b} = {a}"), str(n)
        else:
            yield "arithmetic", prompts[0].format(f"{a} {op} {b}"), str(n)


def _python(fresh):
    used = _used("python")
    rng = random.Random("holdout-functions")
    forms = (
        ("x * {a} + {b}", "multiply x by {a}, then add {b}"),
        ("x * {a} - {b}", "multiply x by {a}, then subtract {b}"),
        ("{b} - x * {a}", "subtract {a} times x from {b}"),
    )
    pools = []
    for expr, words in forms:
        pool = []
        for a, b in product(range(2, 25), range(1, 21)):
            code = "def solve(x): return " + expr.format(a=a, b=b)
            if code not in used:
                pool.append((code, words.format(a=a, b=b)))
        rng.shuffle(pool)
        pools.append(pool)
    prompts = (("I need solve(x) to {}. Write it in one Python line.",
                "This should {}. Send the corrected Python line.\n{}")
               if fresh else ("In one Python line, have solve(x) {}.",
                              "My function should {}. Fix the Python line below.\n{}"))
    for i in range(96):
        code, words = pools[i % 3].pop()
        broken = code.replace("*", rng.choice(("+", "-")))
        if (i >= 32) == fresh:
            kind = "repair" if i % 2 else "write"
            yield kind, prompts[i % 2].format(words, broken), code


def _json(fresh):
    used = _used("json")
    items = sorted({json.loads(text)["item"] for text in used})
    rng = random.Random("holdout-orders")
    options = []
    for item, qty in product(items, range(2, 50)):
        target = json.dumps({"item": item, "qty": qty}, separators=(",", ":"))
        if target not in used:
            options.append((item, qty, target))
    prompts = (("Please add {q} {i} to my order. JSON with item and qty only.",
                "I ordered {n} {i}. Make that {q} instead. Final item and qty in JSON.",
                "I'd like {q} {i} rather than {n}. Give me JSON with item and qty.")
               if fresh else ("I need {q} {i} delivered. Give item and qty as JSON.",
                              "I asked for {n} {i}, but I need {q}. JSON only, item and qty.",
                              "Please ship {q} {i} in place of {n}. Return item and qty as JSON."))
    for i, (item, qty, target) in enumerate(rng.sample(options, 96)):
        old = rng.choice([n for n in range(2, 50) if n != qty])
        if (i >= 32) == fresh:
            kind = "change" if i % 2 else "order"
            prompt = prompts[(0, 1, 0, 2)[i % 4]].format(i=item, q=qty, n=old)
            yield kind, prompt, target


def _control(fresh):
    if fresh:
        capitals = ("Cuba:Havana the_Philippines:Manila Chile:Santiago Morocco:Rabat Iraq:Baghdad "
                    "Nigeria:Abuja Croatia:Zagreb Ecuador:Quito Lebanon:Beirut Ghana:Accra "
                    "Tunisia:Tunis Romania:Bucharest")
        opposites = ("yes:no maximum:minimum pull:push top:bottom positive:negative "
                     "public:private increase:decrease visible:invisible asleep:awake "
                     "legal:illegal guilty:innocent more:less")
        prompts = ("Which city is the capital of {}?", "What's the opposite of {} in English?")
    else:
        capitals = ("Qatar:Doha Russia:Moscow Iran:Tehran Bulgaria:Sofia Serbia:Belgrade "
                    "Uruguay:Montevideo Zimbabwe:Harare Syria:Damascus")
        opposites = ("even:odd absent:present entrance:exit on:off alive:dead "
                     "possible:impossible inner:outer import:export")
        prompts = ("What is the capital city of {}?", "Give the opposite of {}.")
    for city, word in zip(capitals.split(), opposites.split(), strict=True):
        for kind, prompt, pair in zip(("capital", "opposite"), prompts, (city, word), strict=True):
            cue, answer = pair.split(":")
            yield kind, prompt.format(cue.replace("_", " ")), answer


def cases(skill, split):
    """Use check to corroborate validation. Reserve fresh for final scoring."""
    tasks = {"math": _math, "python": _python, "json": _json, "control": _control}
    if split not in ("check", "fresh") or skill not in tasks:
        raise ValueError("Expected math, python, json or control and a check or fresh split")
    return [dict(kind=kind, prompt=prompt, target=target)
            for kind, prompt, target in tasks[skill](split == "fresh")]
