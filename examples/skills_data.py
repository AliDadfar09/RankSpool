"""Small reproducible generation tasks. No files, model calls or real orders."""

import json
import random
from itertools import product

SKILLS = ("math", "python", "json")
_SIZES = {"train": 1008, "valid": 48, "test": 96}

# Each split uses its own wording. The target pools are partitioned separately.
_PROMPTS = {
    "arithmetic": {
        "train": ("Only the integer: {}", "Calculate {}. Number only."),
        "valid": ("{} = ? Reply with one integer.",),
        "test": ("What is {}? Just the result.", "Evaluate {}. Give only a number."),
    },
    "algebra": {
        "train": ("Solve {}. Only x.", "Find x: {}. Number only."),
        "valid": ("{}. Give just the value of x.",),
        "test": ("Which integer x satisfies {}? Answer only.", "If {}, x = ? Integer only."),
    },
    "write": {
        "train": ("Python one line: def solve(x) returning {}.",
                  "Write Python solve(x) for {}. One line only."),
        "valid": ("Code solve(x) in one Python line to return {}.",),
        "test": ("Define solve(x) in Python. Return {}. One line.",
                 "One Python line only. Implement solve(x) for {}."),
    },
    "repair": {
        "train": ("Fix this one-line Python function for {}:\n{}",
                  "Repair in one Python line. Need {}.\n{}"),
        "valid": ("Correct this Python line to return {}:\n{}",),
        "test": ("Expected {}. Rewrite the broken Python line:\n{}",
                 "Debug for {}. Give the entire fixed line only.\n{}"),
    },
    "order": {
        "train": ("JSON item,qty: need {q} {i}.", "Order {q} {i}. Only JSON keys item,qty."),
        "valid": ("Send {q} {i}. Extract item,qty as JSON.",),
        "test": ("Reserve {q} {i} for me. JSON only: item,qty.",
                 "JSON with item and qty: {i}, {q} units please."),
    },
    "change": {
        "train": ("JSON item,qty: change {n} {i} to {q}.",
                  "Make it {q} {i} instead of {n}. Final JSON: item,qty."),
        "valid": ("Update {i} from {n} to {q}. JSON item,qty only.",),
        "test": ("Final item,qty as JSON: {n} {i}, actually {q}.",
                 "Use {q}, not {n}, for {i}. Output JSON item,qty."),
    },
}


def _pool(values, split, seed, divisor=1):
    """Slice one permutation per pool so no target moves between splits."""
    values = list(values)
    random.Random(seed).shuffle(values)
    start = 0
    for name, size in _SIZES.items():
        end = start + size // divisor
        if name == split:
            return values[start:end]
        start = end


def _math(split, rng):
    # Reserve whole answer values across all operators, stratified by decade.
    rng_answers = random.Random(122)
    allowed = set()
    for low in range(-50, 530, 10):
        block = list(range(low, low + 10))
        rng_answers.shuffle(block)
        allowed.update({"train": block[:7], "valid": block[7:8], "test": block[8:]}[split])
    pools = [[] for _ in range(8)]
    for a, b in product(range(2, 24), range(2, 24)):
        problems = (
            (f"{a} + {b}", a + b), (f"x + {b} = {a}", a - b),
            (f"{a} - {b}", a - b), (f"x - {b} = {a}", a + b),
            (f"{a} * {b}", a * b), (f"x * {b} = {a * b}", a),
            (f"{a * b} / {b}", a), (f"x / {b} = {a}", a * b),
        )
        for pool, (problem, answer) in zip(pools, problems, strict=True):
            if answer in allowed:
                pool.append((problem, answer))
    for pool in pools:
        rng.shuffle(pool)
    for i in range(_SIZES[split]):
        kind = ("arithmetic", "algebra")[i % 2]
        problem, answer = pools[i % 8].pop()
        yield kind, rng.choice(_PROMPTS[kind][split]).format(problem), str(answer)


def _python(split, rng):
    # Distinct affine functions even when compared by behavior, not just syntax.
    forms = (
        ("x * {a} + {b}", "x times {a} plus {b}"),
        ("x * {a} - {b}", "x times {a} minus {b}"),
        ("{b} - x * {a}", "{b} minus {a} times x"),
    )
    pairs = list(product(range(2, 25), range(1, 21)))
    pools = [_pool(pairs, split, f"formula-{i}", 3) for i in range(3)]
    for i in range(_SIZES[split]):
        kind = ("write", "repair")[i % 2]
        a, b = pools[i % 3].pop()
        expression, description = forms[i % 3]
        target = "def solve(x): return " + expression.format(a=a, b=b)
        bug = target.replace("*", rng.choice(("+", "-")))
        prompt = rng.choice(_PROMPTS[kind][split]).format(description.format(a=a, b=b), bug)
        yield kind, prompt, target


def _json(split, rng):
    items = ("mugs pens bags books chairs cups plates forks bowls lamps towels boxes "
             "pencils cards socks hats shirts balls jars clips mats cables keys pins "
             "rings pots coats boots caps bottles").split()
    orders = _pool(product(items, range(2, 50)), split, "orders")
    for index, (item, qty) in enumerate(orders):
        kind = ("order", "change")[index % 2]
        old = rng.choice([n for n in range(2, 50) if n != qty])
        prompt = rng.choice(_PROMPTS[kind][split]).format(i=item, q=qty, n=old)
        yield kind, prompt, json.dumps({"item": item, "qty": qty}, separators=(",", ":"))


def _control(split):
    if split == "valid":
        capital = ("France:Paris Spain:Madrid Italy:Rome Japan:Tokyo Egypt:Cairo Canada:Ottawa "
                   "Kenya:Nairobi Ireland:Dublin Peru:Lima Portugal:Lisbon Austria:Vienna "
                   "Norway:Oslo Germany:Berlin Denmark:Copenhagen Greece:Athens")
        opposite = ("hot:cold wet:dry full:empty left:right night:day buy:sell "
                    "open:closed early:late north:south loud:quiet fast:slow "
                    "old:new near:far high:low happy:sad")
        prompts = ("Capital of {}? One word.", "Opposite of {}? One word.")
    else:
        capital = ("China:Beijing Finland:Helsinki Poland:Warsaw Sweden:Stockholm "
                   "Australia:Canberra Turkey:Ankara Thailand:Bangkok Hungary:Budapest "
                   "Iceland:Reykjavik Jordan:Amman Nepal:Kathmandu Pakistan:Islamabad "
                   "Vietnam:Hanoi Belgium:Brussels Oman:Muscat")
        opposite = ("up:down east:west true:false first:last tall:short strong:weak "
                    "before:after win:lose light:dark inside:outside smooth:rough "
                    "hard:soft wide:narrow always:never clean:dirty")
        prompts = ("Name the capital of {}. City only.", "Give one antonym for {}. Word only.")
    for city, word in zip(capital.split(), opposite.split(), strict=True):
        for kind, prompt, pair in zip(("capital", "opposite"), prompts, (city, word), strict=True):
            cue, answer = pair.split(":")
            yield kind, prompt.format(cue), answer


def cases(skill, split):
    """Return fresh examples in balanced pairs, including for short prefixes."""
    if split not in _SIZES:
        raise ValueError("split must be train, valid or test")
    if skill == "control":
        if split == "train":
            raise ValueError("unrelated controls are evaluation only")
        rows = _control(split)
    else:
        if skill not in SKILLS:
            raise ValueError(f"unknown skill: {skill}")
        generate = {"math": _math, "python": _python, "json": _json}[skill]
        rows = generate(split, random.Random(f"{skill}-{split}"))
    return [dict(prompt=prompt, target=target, kind=kind) for kind, prompt, target in rows]
