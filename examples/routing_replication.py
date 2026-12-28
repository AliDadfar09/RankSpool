"""Second independent mixed benchmark, reserved for final replication only.

Only the prompt belongs in the inference request. Every prompt and reference is
authored separately from the training tasks and first routing benchmark. Unknown
prompts are scored for fallback routing only.
"""

import json
import random


_ARITHMETIC = (
    ("426+87?", 513),
    ("What's the sum of 379 and 88?", 467),
    ("Can you add 109 to -254?", -145),
    ("305 - 664", -359),
    ("What's 99 minus a negative 14?", 113),
    ("Take 123 off 401 for me.", 278),
    ("What does 38 times 23 equal?", 874),
    ("-42 × 11", -462),
    ("Need the answer to 54*31.", 1674),
    ("Can you do 702 ÷ 13?", 54),
    ("980 divided by 35?", 28),
    ("-832 / 16", -52),
)

_ALGEBRA = (
    ("Help me solve x - 134 = 86.", 220),
    ("x + 47 = -35. What should x be?", -82),
    ("What is x here? 41x = 492", 12),
    ("27 = x / 24", 648),
    ("Can you find x? 91 - x = 138", -47),
    ("I have -6*x = 186. Solve for x.", -31),
    ("Solve 8x + 15 = 111.", 12),
    ("What value of x gives 46 - 7*x = 81?", -5),
    ("x / 8 - 11 = 5. What's x?", 128),
    ("I need the solution to 5(x + 4) = 95.", 15),
    ("Can you isolate x in 5*x + 9 = 3*x + 45?", 18),
    ("Find x in (x - 17) / 3 = -8.", -7),
)

_MULTISTEP = (
    ("39 + 16 * 5 = ?", 119),
    ("Can you do (39 + 16) * 5 for me?", 275),
    ("64 - 7 × 12", -20),
    ("I need an answer for 280 / 7 + 25.", 65),
    ("How much is 21 * (17 - 23)?", -126),
    ("Calculate (101 + 25) ÷ 9.", 14),
    ("-51 + 43 - 19", -27),
    ("What is 26*5 - 8*9?", 58),
    ("Could you work out (120 - 24) / (9 + 7)?", 6),
    ("(8 + 11) * 4 - 102", -26),
    ("Find 52 - 3 * (7 + 8).", 7),
    ("What do you get from 5 * (13 - 4 * 6) + 43?", -12),
)

_WORD = (
    ("We sold 138 tickets online and 72 at the door. How many tickets in total?", 210),
    ("I ran 18 km on Saturday and 13 km on Sunday. How far did I run altogether?", 31),
    ("My Python class had 33 students. 9 more joined. How many students now?", 42),
    ("I spent 73 of my 150 credits. How many do I have left?", 77),
    ("84 people signed up but 19 dropped out. How many stayed?", 65),
    ("It was 6 degrees before a drop of 17 degrees. What's the temperature now?", -11),
    ("A crate holds 18 bottles. How many bottles fit in 13 crates?", 234),
    ("I read 25 pages a day for 6 days. How many pages did I read?", 150),
    ("One JSON record uses 42 bytes. How many bytes do 12 such records use?", 504),
    ("Split 168 oranges evenly among 14 children. How many oranges per child?", 12),
    ("We paid 225 dirhams for 9 identical meals. How much was each meal?", 25),
    ("If we put 132 students in 11 equal groups, how many students per group?", 12),
)

# Store both free-form instructions and independent reference programs.
_WRITE = (
    ("Can you code solve(x) in Python for 27*x + 6?", "x * 27 + 6"),
    ("I want a Python function solve(x) that triples x then subtracts 72.", "x * 3 - 72"),
    ("Turn 68 - 4*x into a Python one-liner named solve(x).", "68 - x * 4"),
    ("Please define solve(x) to multiply x by 31, then add 8.", "x * 31 + 8"),
    ("My Python homework needs solve(x) returning x * 26 - 17.", "x * 26 - 17"),
    ("Express 12 minus 29 times x as a function named solve(x).", "12 - x * 29"),
    ("Could you give me def solve(x) for x times 12 plus 71?", "x * 12 + 71"),
    ("How do I implement solve(x) for 30x - 9 in Python?", "x * 30 - 9"),
    ("One line of Python, please. Define solve(x) to return 65 minus twice x.", "65 - x * 2"),
    ("I need solve(x) in Python for the equation y = 32*x + 15.", "x * 32 + 15"),
    ("Write the function solve(x) that subtracts 14 from 28 times x.", "x * 28 - 14"),
    ("Return just the code for solve(x). The rule is 16 - 25*x.", "16 - x * 25"),
)

_REPAIR = (
    ("I need 26*x + 5. Fix my function.", "x + 26 + 5", "x * 26 + 5"),
    ("It should give 4 times x minus 74. Correct the line.", "x * 4 + 74", "x * 4 - 74"),
    ("I want 18 minus 30 times x. Please debug this.", "18 - x + 30", "18 - x * 30"),
    ("Can you fix my Python? The formula is 9*x + 67.", "x * 9 - 67", "x * 9 + 67"),
    ("Make this return 25*x - 16 as intended.", "x - 25 - 16", "x * 25 - 16"),
    ("Correct the implementation of 71 - 8*x.", "71 + x * 8", "71 - x * 8"),
    ("The code should multiply x by 29 then add 4. What's the corrected line?",
     "x - 29 + 4", "x * 29 + 4"),
    ("Please repair my function for 33 times x minus 11.", "x + 33 - 11", "x * 33 - 11"),
    ("Rewrite this to compute 9 - 27*x.", "9 - x - 27", "9 - x * 27"),
    ("It's meant to add 78 to twice x. Give the fixed function.", "x * 2 - 78", "x * 2 + 78"),
    ("Fix this definition to match 31*x - 19.", "x + 31 - 19", "x * 31 - 19"),
    ("My rule is 79 minus 6 times x. Correct this Python line.", "79 + x * 6", "79 - x * 6"),
)

_ORDER = (
    ("Can you make a JSON entry for 32 magnets?", "magnets", 32),
    ("The delivery has 13 buckets. I need just the item and qty fields.", "buckets", 13),
    ("Please convert 'send us 8 hammers' into a JSON order.", "hammers", 8),
    ("I need item and qty from this request for 19 sponges.", "sponges", 19),
    ("We're buying 27 clocks. Give the order as JSON.", "clocks", 27),
    ("Extract two keys, item and qty, from my order of 16 pillows.", "pillows", 16),
    ("Inventory update for 23 helmets. Just JSON, please.", "helmets", 23),
    ("Can you structure the 11 printers as a record with item and qty?", "printers", 11),
    ("I'd like JSON for the following purchase: 14 vases.", "vases", 14),
    ("Please format 7 tripods for our order form using item and qty.", "tripods", 7),
    ("Convert our request for 41 badges to JSON for a Python app.", "badges", 41),
    ("Put the purchase of 26 wallets into one object with item and qty.", "wallets", 26),
)

_CHANGE = (
    ("I asked for 12 magnets. Actually I need 21. Can I get that in JSON?", "magnets", 21),
    ("Change my order from 16 buckets to 22. Give item and qty.", "buckets", 22),
    ("Please send the updated JSON for 14 hammers instead of 10.", "hammers", 14),
    ("Reduce sponges from 30 to 17. Extract the final item and qty.", "sponges", 17),
    ("Now we need 23 clocks. The original count was 19. Make a JSON record.", "clocks", 23),
    ("Correction to my order: 28 pillows replace the 9 I requested. Return item and qty.", "pillows", 28),
    ("I meant 11 helmets, not 27. Give me the revised JSON.", "helmets", 11),
    ("Order of 20 printers is now 15. Format the latest count and item as JSON.", "printers", 15),
    ("The client changed vases from 14 to 24. Extract the new item and qty.", "vases", 24),
    ("I wrote 12 tripods on the form by accident. Use 9 in the JSON.", "tripods", 9),
    ("For the item and qty fields, use 33 badges instead of 39.", "badges", 33),
    ("Create updated JSON with 35 wallets. Please ignore the previous 40.", "wallets", 35),
)

_CONTROL = (
    ("capital", "What is the constitutional capital of Bolivia?", "Sucre"),
    ("capital", "I need the name of the capital city of Botswana.", "Gaborone"),
    ("capital", "Which city is the capital of Montenegro?", "Podgorica"),
    ("capital", "In geography, which city is the capital of Mali?", "Bamako"),
    ("capital", "What's the name of the capital of Jamaica?", "Kingston"),
    ("capital", "Can you recall the capital of Namibia?", "Windhoek"),
    ("capital", "Tell me which city is the capital of Algeria.", "Algiers"),
    ("capital", "For a Python dictionary, what's the capital of the Bahamas?", "Nassau"),
    ("opposite", "What is the reverse of the verb 'accept'?", "reject"),
    ("opposite", "What's the opposite direction to 'inward'?", "outward"),
    ("opposite", "What's the opposite of the word 'incomplete'?", "complete"),
    ("opposite", "I'd like the opposite of 'depart'.", "arrive"),
    ("opposite", "Which word means the opposite of 'gain' as a noun?", "loss"),
    ("opposite", "Name the opposite of 'northbound'.", "southbound"),
    ("opposite", "Find the opposite of 'employer'.", "employee"),
    ("opposite", "Tell me the opposite of 'temporary' in one word.", "permanent"),
)

_UNKNOWN = (
    ("ambiguous", "Could you do the other one?"),
    ("ambiguous", "I got a different result. Why?"),
    ("ambiguous", "Turn this into something I can use."),
    ("ambiguous", "I need help with this question."),
    ("ambiguous", "What would you suggest?"),
    ("ambiguous", "Try again with my changes."),
    ("unsupported", "Is a python a mammal or a reptile?"),
    ("unsupported", "Can you define the word equation?"),
    ("unsupported", "Which is easier for a beginner, Python or Java?"),
    ("unsupported", "What is the difference between a JSON object and an array?"),
    ("unsupported", "Draft an email asking for a refund on 7 damaged boxes."),
    ("unsupported", "What does the abbreviation qty stand for?"),
    ("unsupported", "Write a short story about the number 12."),
    ("unsupported", "Translate 'I like maths' to Spanish."),
    ("unsupported", "Recommend a good calculator for algebra class."),
    ("unsupported", "Give me a title for my presentation on JSON files."),
)


def cases():
    """Rebuild the question list without changes from previous invocations."""
    rows = []
    for kind, samples in (("arithmetic", _ARITHMETIC), ("algebra", _ALGEBRA),
                          ("multistep", _MULTISTEP), ("word", _WORD)):
        rows.extend(("math", kind, question, str(answer)) for question, answer in samples)
    prefix = "def solve(x): return "
    rows.extend(("python", "write", question, prefix + expression)
                for question, expression in _WRITE)
    rows.extend(("python", "repair", question + "\n" + prefix + bug, prefix + expression)
                for question, bug, expression in _REPAIR)
    for kind, samples in (("order", _ORDER), ("change", _CHANGE)):
        for question, item, quantity in samples:
            record = json.dumps({"item": item, "qty": quantity}, separators=(",", ":"))
            rows.append(("json", kind, question, record))
    rows.extend(("control", kind, question, answer) for kind, question, answer in _CONTROL)
    rows.extend(("unknown", kind, question, None) for kind, question in _UNKNOWN)
    random.Random("routing-replication-v1").shuffle(rows)
    return [dict(task=task, kind=kind, prompt=prompt, target=target)
            for task, kind, prompt, target in rows]
