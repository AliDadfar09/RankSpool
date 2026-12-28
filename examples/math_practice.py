"""Independent math practice and scale selection sets. No inputs from the routing test."""

import random

TRAIN = 2048
VALID = 192


def practice(split):
    if split not in ("train", "valid"):
        raise ValueError("Use train or valid")
    rng = random.Random("rankspool-math-v3-" + split)
    valid = split == "valid"
    plain = (("Please work out {}.", "I need a number for {}.", "Can you evaluate {} for me?")
             if valid else ("Calculate {}.", "Only the value of {}.", "How much is {}?",
                            "Compute {} now.", "What is {}?", "Find the result of {}."))
    algebra = (("Find the unknown in {}.", "What x would make {} hold?")
               if valid else ("Solve for x in {}.", "If {}, what is x?", "Give x for {}.",
                              "Find x. {}", "Which x satisfies {}?"))
    seen = set()
    rows = []
    for i in range(VALID if valid else TRAIN):
        choice = i % 16
        while True:
            a, b, c = rng.randint(2, 79), rng.randint(2, 69), rng.randint(1, 25)
            m, n = rng.randint(2, 21), rng.randint(2, 23)
            x = rng.randint(-31, 52)
            if choice < 4:
                expr, result = ((f"{a} + {b}", a+b), (f"{a} - {b}", a-b),
                                (f"{m} * {n}", m*n), (f"{a*m} / {m}", a))[choice]
                prompt = rng.choice(plain).format(expr)
                kind = "arithmetic"
            elif choice < 10:
                expr, result = ((f"x + {a} = {x+a}", x), (f"x - {b} = {x-b}", x),
                                (f"x * {m} = {x*m}", x), (f"x / {m} = {n}", n*m),
                                (f"{m}x + {b} = {m*x+b}", x), (f"{b} - x = {b-x}", x))[choice-4]
                prompt = rng.choice(algebra).format(expr)
                kind = "algebra"
            elif choice < 13:
                expr, result = ((f"({a} - {b}) * {m}", (a-b)*m),
                                (f"{a} + {m} * {n}", a+m*n),
                                (f"({m*n} / {n}) - {c}", m-c))[choice-10]
                prompt = rng.choice(plain).format(expr)
                kind = "multistep"
            else:
                if valid:
                    prompt, result = ((f"Add {a} and {b} together for me.", a+b),
                                      (f"Each bag holds {m} tokens. How many tokens in {n} bags?", m*n),
                                      (f"I take {c} from {a+c}. How many remain?", a))[choice-13]
                else:
                    prompt, result = ((f"What is the sum of {a} and {b}?", a+b),
                                      (f"We have {n} boxes of {m} toys each. How many toys in total?", m*n),
                                      (f"I had {a+c} apples and sold {c}. How many are left?", a))[choice-13]
                kind = "word"
            if prompt not in seen:
                seen.add(prompt)
                rows.append(dict(prompt=prompt, target=str(result), kind=kind))
                break
    return rows
