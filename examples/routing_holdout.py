"""Independent, fixed evaluation for automatic routing. Never use it for fitting.

Each prompt is given to the application on its own. The task, kind and target are
for scoring after inference. Unknowns have no single well-defined specialist answer.
Python and JSON targets are new. Basic arithmetic can repeat a numerical result
without repeating a question. These are synthetic requests, not user transcripts.
"""

import json
import random


_ARITHMETIC = (
    ("67 + 85", 152),
    ("Quick check, what's 508 + 36?", 544),
    ("Can you add -18 + 61 for me?", 43),
    ("Find the total of 224 + 97.", 321),
    ("How much do I get for 427+183?", 610),
    ("Calculate (-65) + (-28).", -93),
    ("Take 94 - 135. What's left?", -41),
    ("908 - 119 = ?", 789),
    ("I need 67 minus 245.", -178),
    ("-17 - 23", -40),
    ("Subtract 406 from 700.", 294),
    ("Please compute 80 - (-27).", 107),
    ("What does 18 × 29 come to?", 522),
    ("Multiply 32 by 17.", 544),
    ("-24 * 13", -312),
    ("58 times 7?", 406),
    ("Give me the product of 54 and 16.", 864),
    ("Quick calculation: 63*21.", 1323),
    ("756 / 21", 36),
    ("How much is 924 divided by 14?", 66),
    ("-456 ÷ 12 = ?", -38),
    ("How much does 960 / 32 give?", 30),
    ("Divide 675 by 25 for me.", 27),
    ("I want the quotient of 828 and 9.", 92),
)

_ALGEBRA = (
    ("x + 72 = 45", -27),
    ("Which x works here? 160 = x + 97", 63),
    ("Find the missing x in x - 96 = 45.", 141),
    ("I get 41 - x = 90. What is x?", -49),
    ("For x * 14 = 490, how large is x?", 35),
    ("Find x if 13x = -169.", -13),
    ("Can you get x from x / 18 = 31?", 558),
    ("What is x when -23 = x / 11?", -253),
    ("x + 39 = -17. Solve for x please.", -56),
    ("Please isolate x in 114 - x = 35.", 79),
    ("Solve 29 * x = 319 for me.", 11),
    ("x ÷ 7 = 29. What's x?", 203),
    ("4x + 7 = 59", 13),
    ("If 5*x - 16 = -51, find x.", -7),
    ("Which number solves 7 * x + 30 = 16?", -2),
    ("Solve for x in 9x - 22 = 113.", 15),
    ("What x makes 2 * (x + 9) = 54?", 18),
    ("3(x - 7) = 42. Find x.", 21),
    ("Can you solve 7 + x / 4 = 18?", 44),
    ("Rearrange 20 - 3*x = 50 to find x.", -10),
    ("Solve 2*x + 14 = 5*x - 7.", 7),
    ("What is x if 6x - 9 = 2x + 55?", 16),
    ("Work out x. (x + 8) / 5 = 9", 37),
    ("I need x for -3*x + 17 = 2.", 5),
)

_MULTISTEP = (
    ("Compute 19 + 6 * 12.", 91),
    ("(19 + 6) * 12", 300),
    ("What's 91 - 12 * 8?", -5),
    ("Could you evaluate (83 - 39) / 4?", 11),
    ("How much is 96 / 8 + 17?", 29),
    ("Work out 11 * (7 - 14).", -77),
    ("Evaluate 130 - (49 + 97).", -16),
    ("25 × 4 - 67 = ?", 33),
    ("I got stuck on (101 - 5) ÷ 12.", 8),
    ("What is 9 * 12 - 4 * 17?", 40),
    ("-12 + 45 - 68", -35),
    ("Please simplify 120 / 5 / 3.", 8),
    ("Solve 3 * (8 + 7) - 63.", -18),
    ("Calculate (64 / 8 + 3) * 9.", 99),
    ("(18 + 14) * (11 - 6) = ?", 160),
    ("How much is (75 - 19) / (12 - 5)?", 8),
    ("Find the answer to 132 - 2 * (31 + 9).", 52),
    ("What do you get for -7 * (4 + 5) + 11?", -52),
    ("21 + 112 / 7 - 45", -8),
    ("Give me the value of 3 * (4 + 2 * 5).", 42),
    ("Check 800 - (72 / 3) * 15 for me.", 440),
    ("Try 6 * 7 + 8 * 9 - 13.", 101),
    ("I need (6 + 12) * 5 / 3.", 30),
    ("What's (13 - 29) * (-6) + 8?", 104),
)

_WORD = (
    ("We packed 46 boards on Monday and 39 on Tuesday. How many in total?", 85),
    ("I saved 135 dirhams and then another 47. How much do I have?", 182),
    ("A train has 58 people on board. 27 get on. How many are aboard now?", 85),
    ("My Python script passed 23 tests, then passed 19 more. How many passed altogether?", 42),
    ("An order has 38 mugs and 17 bowls. How many items are there?", 55),
    ("There were 112 seats. We installed 39 more. How many seats now?", 151),
    ("I had 93 pens and gave away 38. How many pens remain?", 55),
    ("The temperature was 8 degrees and fell by 21. What is it now?", -13),
    ("A tank held 245 litres before we used 68. How many litres are left?", 177),
    ("Out of 120 JSON records, 27 were rejected. How many were accepted?", 93),
    ("I owed 80 and paid back 47. How much do I still owe?", 33),
    ("We need 144 tickets and have 87. How many more do we need?", 57),
    ("There are 12 trays with 16 buns each. How many buns altogether?", 192),
    ("Each ticket costs 35 dirhams. What do 6 tickets cost?", 210),
    ("We drove 47 km each day for 8 days. How many km was that?", 376),
    ("A hall has 18 rows of 24 chairs. How many chairs is that?", 432),
    ("I ordered 14 packs of 9 pencils each. How many pencils did I order?", 126),
    ("Each of 28 teams sent 5 players. How many players arrived?", 140),
    ("Divide 156 apples equally among 12 people. How many apples per person?", 13),
    ("If 15 books cost 180 dirhams in total, what does one book cost?", 12),
    ("We share 189 cards equally between 7 friends. How many does each get?", 27),
    ("Pack 192 cans into boxes of 8. How many boxes will we fill?", 24),
    ("I finished 270 pages over 9 equal sessions. How many pages per session?", 30),
    ("A Python course splits 168 students into 6 equal classes. How many per class?", 28),
)


# The stored coefficients directly specify the result a*x + b. All are outside
# the previous function pool. Every repair includes a faulty line for context.
_WRITE = (
    ("Write solve(x) in Python to return 7*x + 29.", 7, 29),
    ("I need a Python function solve(x) for 12 times x minus 26.", 12, -26),
    ("Please implement solve(x) so it returns 30 minus 8 times x.", -8, 30),
    ("Code a one-line solve(x) that gives me 4 * x + 33.", 4, 33),
    ("In Python, define solve(x) as x multiplied by 19, less 22.", 19, -22),
    ("Complete def solve(x) for 25 - 3*x.", -3, 25),
    ("Give me the function solve(x) in Python. Multiply x by 5 and add 41.", 5, 41),
    ("My formula is 6x - 27. Can you code it as solve(x)?", 6, -27),
    ("Create solve(x) in Python. Take 11 times x away from 40.", -11, 40),
    ("Return a working def solve(x) for 9 times x plus 36.", 9, 36),
    ("Can you write solve(x) to compute 8*x - 25 in Python?", 8, -25),
    ("Implement a Python function named solve(x) for the rule 39 - 14*x.", -14, 39),
    ("Write the body and signature for solve(x). I want 15*x + 28.", 15, 28),
    ("I need a Python one-liner called solve(x) to double x then subtract 44.", 2, -44),
    ("Turn 47 minus 6 times x into a one-line def solve(x).", -6, 47),
    ("Draft solve(x) for a Python quiz. It should give 18 times x plus 24.", 18, 24),
    ("Give Python code for solve(x), with output 13*x - 31.", 13, -31),
    ("How would you define solve(x) in Python to return 61 - 4*x?", -4, 61),
    ("Write solve(x) to take x times 3 and add 23. Python please.", 3, 23),
    ("Convert this rule to a function solve(x): 16x - 37.", 16, -37),
    ("I need a Python def named solve(x). Compute 32 minus x times 7.", -7, 32),
    ("For my calculator, code solve(x) in Python to return x*10 + 52.", 10, 52),
    ("Build solve(x) for 21 times x less 34. Reply in Python.", 21, -34),
    ("Python function please. Call it solve(x), returning 56 - 12*x.", -12, 56),
)

_REPAIR = (
    ("Fix this to return 6*x + 33.", 6, 33),
    ("This function should return 11 times x minus 23. Please correct it.", 11, -23),
    ("I need 24 minus 5 times x. What's the corrected Python function?", -5, 24),
    ("Repair the calculation to give 9*x + 47.", 9, 47),
    ("My Python result is wrong. It should be 13 times x minus 29. Rewrite it.", 13, -29),
    ("The rule is 51 - 8*x. Fix my implementation.", -8, 51),
    ("Please debug this line. I want 4 times x plus 43.", 4, 43),
    ("Return the corrected function. Expected output is 8*x - 38.", 8, -38),
    ("I meant 29 - 16*x. Can you fix my code?", -16, 29),
    ("The function must multiply by 17 then add 35. Correct it.", 17, 35),
    ("It should evaluate 3x - 64. Rewrite the Python line.", 3, -64),
    ("Correct the operator so this returns 26 minus 7 times x.", -7, 26),
    ("Give me the fixed version that outputs 22*x + 25.", 22, 25),
    ("I need to subtract 31 after multiplying by 9. Repair this.", 9, -31),
    ("My formula was 43 - 2*x. Please give me the right code.", -2, 43),
    ("Please correct this so the result is 15 times x plus 32.", 15, 32),
    ("Debug my function to return 19*x - 28.", 19, -28),
    ("The intended value is 34 minus x times 3. Return the fixed line.", -3, 34),
    ("Rewrite the broken function for 14 times x plus 27.", 14, 27),
    ("Can you fix the sign or operator? Expected 20*x - 42.", 20, -42),
    ("Correct this Python definition for 57 - 10*x.", -10, 57),
    ("I need a working version to compute 5*x + 49.", 5, 49),
    ("That was meant to be 17 times x minus 59. Fix the code.", 17, -59),
    ("Make my code compute 48 minus 9 times x correctly.", -9, 48),
)


def _functions():
    for kind, samples in (("write", _WRITE), ("repair", _REPAIR)):
        for i, (prompt, a, b) in enumerate(samples):
            expr = f"x * {a} {'+' if b > 0 else '-'} {abs(b)}" if a > 0 else f"{b} - x * {-a}"
            target = "def solve(x): return " + expr
            if kind == "repair":
                prompt += "\n" + target.replace("*", "+" if i % 2 else "-")
            yield "python", kind, prompt, target


_ORDER = (
    ("Could you turn my order for 17 rulers into JSON?", "rulers", 17),
    ("Please extract item and qty for my shipment of 28 markers.", "markers", 28),
    ("I want 9 folders. Return the order as a JSON object.", "folders", 9),
    ("Convert '13 notebooks' to a record with keys item and qty.", "notebooks", 13),
    ("Format this in JSON for the warehouse. We need 34 erasers.", "erasers", 34),
    ("We ordered 7 binders. Can I have the item and qty fields?", "binders", 7),
    ("Receipt entry for 23 brushes, as JSON please.", "brushes", 23),
    ("Use just two fields, item and qty, for 46 envelopes.", "envelopes", 46),
    ("Order line: 16 mirrors. Give me JSON only.", "mirrors", 16),
    ("My app needs a JSON object for a purchase of 12 candles.", "candles", 12),
    ("I bought 21 cushions. Pull out item and qty in one object.", "cushions", 21),
    ("A delivery of 32 trays arrived. Convert to JSON, item and qty.", "trays", 32),
    ("Please record 6 kettles in JSON for inventory.", "kettles", 6),
    ("Extract these as item and qty from 'Please send 43 spoons'.", "spoons", 43),
    ("Can you serialize 27 blankets as a single JSON order?", "blankets", 27),
    ("Format the following order using item and qty keys: 14 ladders.", "ladders", 14),
    ("Write a JSON record from this note: 5 keyboards.", "keyboards", 5),
    ("Make the order for 30 screens machine readable with item and qty.", "screens", 30),
    ("I need a JSON payload describing 26 routers.", "routers", 26),
    ("Record 33 chargers for the Python lab. Output a JSON object.", "chargers", 33),
    ("Invoice says 15 adapters. Give item and qty as a single record.", "adapters", 15),
    ("The note reads '11 umbrellas'. Make a JSON object out of it.", "umbrellas", 11),
    ("Put 37 scarves in the order record with item and qty fields.", "scarves", 37),
    ("Can I get 29 baskets written as JSON with numeric qty?", "baskets", 29),
)

_CHANGE = (
    ("I requested 14 rulers but only need 8. Send the final order as JSON.", "rulers", 8),
    ("Replace 9 markers with 18 markers. Extract the revised item and qty.", "markers", 18),
    ("The final order is 19 folders, replacing 7. JSON please.", "folders", 19),
    ("I said 25 notebooks. Correction, 31. Update the JSON.", "notebooks", 31),
    ("Make that 38 erasers instead of 24. Give the final item and qty fields.", "erasers", 38),
    ("My order for 18 binders has dropped to 5. Output a JSON record.", "binders", 5),
    ("The 16 brushes were a typo. I meant 36. Return JSON.", "brushes", 36),
    ("Use the newer quantity of 30 envelopes, replacing 12. JSON only.", "envelopes", 30),
    ("Revise mirrors from 25 to 10. Return an object with item and qty.", "mirrors", 10),
    ("Please give me JSON for 15 candles in place of the original 26.", "candles", 15),
    ("I changed 11 cushions to 23. What's the final JSON object?", "cushions", 23),
    ("The new count is 17 trays. The old count was 12. Extract item and qty.", "trays", 17),
    ("Turn this change into JSON. The count of kettles was 8, now 21.", "kettles", 21),
    ("Return the order JSON. We want 28 spoons, replacing the 38.", "spoons", 28),
    ("I need 22 blankets after all. Ignore my earlier 15. Send item and qty.", "blankets", 22),
    ("Old order: 21 ladders. Correct order: 9 ladders. Give me JSON.", "ladders", 9),
    ("Output the revised item and qty. We cut keyboards from 40 to 16.", "keyboards", 16),
    ("Update the JSON to show 14 screens instead of 32.", "screens", 14),
    ("Only 11 routers are needed now. We had planned on 18. JSON please.", "routers", 11),
    ("I ordered 34 chargers by mistake and need 19. Generate the corrected JSON.", "chargers", 19),
    ("Use 41 adapters. The previous count of 39 is obsolete. Extract item and qty.", "adapters", 41),
    ("Record the final order in JSON: 16 umbrellas, sorry, 37 umbrellas.", "umbrellas", 37),
    ("Give item and qty for the new order of 10 scarves. Previously 24.", "scarves", 10),
    ("The quantity of baskets should be 42, up from 21. Show me the updated JSON.", "baskets", 42),
)

_CAPITALS = (
    ("What city serves as the capital of Albania?", "Tirana"),
    ("Can you name the capital of Bangladesh?", "Dhaka"),
    ("Tell me the capital of Mongolia.", "Ulaanbaatar"),
    ("For my quiz, name the capital of Slovakia.", "Bratislava"),
    ("What is the national capital of Rwanda?", "Kigali"),
    ("Which city is Latvia's capital?", "Riga"),
    ("I'd like the name of the capital of Senegal.", "Dakar"),
    ("In one word, what is the capital of Armenia?", "Yerevan"),
    ("Name the capital city of Estonia.", "Tallinn"),
    ("What's the capital city of Georgia, the country?", "Tbilisi"),
    ("Which city is the capital of Azerbaijan?", "Baku"),
    ("What is Slovenia's capital called?", "Ljubljana"),
    ("Can you tell me the capital of Zambia?", "Lusaka"),
    ("Which city is the capital of Uzbekistan?", "Tashkent"),
    ("For a geography test I need the capital of Laos.", "Vientiane"),
    ("Where is the capital of Angola? City name only.", "Luanda"),
    ("Give me one word for the capital of Uganda.", "Kampala"),
    ("I need the capital of Bhutan.", "Thimphu"),
    ("What's the capital of Lithuania?", "Vilnius"),
    ("For a Python quiz app, give only the capital of Belarus.", "Minsk"),
)

_OPPOSITES = (
    ("In American English, what is the opposite of clockwise?", "counterclockwise"),
    ("Give the antonym of married.", "single"),
    ("Choose the opposite of 'above'.", "below"),
    ("I need the opposite of 'in'.", "out"),
    ("What is the opposite direction to northeast?", "southwest"),
    ("In one word, what is the opposite of 'together'?", "apart"),
    ("Finish the pair with the opposite: leftmost and ___", "rightmost"),
    ("Complete this pair of opposites: front and ___.", "back"),
    ("Which verb is the opposite of 'lend'?", "borrow"),
    ("I want an antonym for 'internal'.", "external"),
    ("Which word is the opposite of 'vertical'?", "horizontal"),
    ("For a quiz, give the opposite of 'female'.", "male"),
    ("What is the opposite of the verb 'inhale'?", "exhale"),
    ("Name the opposite of 'remember'.", "forget"),
    ("Which word is the opposite of 'upstairs'?", "downstairs"),
    ("What's the cardinal direction opposite to northwest?", "southeast"),
    ("What is the opposite of 'success'?", "failure"),
    ("What's the grammatical opposite of 'plural'?", "singular"),
    ("I need the opposite of 'indoor'. One word.", "outdoor"),
    ("For a JSON vocabulary list, what is the opposite of 'upper'?", "lower"),
)

# These ask for clarification, ordinary conversation, or capabilities outside
# the three specialist contracts. No unique specialist answer is scored.
_UNKNOWN = (
    ("ambiguous", "Could you fix that for me?"),
    ("ambiguous", "Can you help with my homework?"),
    ("ambiguous", "Show the answer from before."),
    ("ambiguous", "Make this shorter."),
    ("ambiguous", "What's missing from my list?"),
    ("ambiguous", "Put these in order."),
    ("ambiguous", "Please update it."),
    ("ambiguous", "What's the best way to approach this problem?"),
    ("unsupported", "What kind of habitat does a python live in?"),
    ("unsupported", "Explain what JSON means in plain English."),
    ("unsupported", "Write a poem about a maths class."),
    ("unsupported", "Summarize the history of Python in two sentences."),
    ("unsupported", "Suggest a name for my calculator app."),
    ("unsupported", "Can you recommend a book on linear equations?"),
    ("unsupported", "My order of 12 mugs arrived damaged. Write a complaint."),
    ("unsupported", "What is the difference between JSON and YAML?"),
    ("unsupported", "Which keyboard shortcut opens a terminal?"),
    ("unsupported", "Translate 'please send ten apples' into French."),
    ("unsupported", "Explain why division by zero is undefined."),
    ("unsupported", "Write a thank-you note for the 4 gifts I received."),
    ("unsupported", "Tell me a joke about a programmer."),
    ("unsupported", "Describe what an item code looks like."),
    ("unsupported", "Draft a reminder for my meeting at 3:30 tomorrow."),
    ("unsupported", "What is the plural of 'equation'?"),
)


def cases():
    """Return the same mixed set in a reproducible order, with fresh dicts."""
    rows = []
    for kind, examples in (("arithmetic", _ARITHMETIC), ("algebra", _ALGEBRA),
                           ("multistep", _MULTISTEP), ("word", _WORD)):
        rows.extend(("math", kind, prompt, str(answer)) for prompt, answer in examples)
    rows.extend(_functions())
    for kind, examples in (("order", _ORDER), ("change", _CHANGE)):
        for prompt, item, qty in examples:
            target = json.dumps({"item": item, "qty": qty}, separators=(",", ":"))
            rows.append(("json", kind, prompt, target))
    for kind, examples in (("capital", _CAPITALS), ("opposite", _OPPOSITES)):
        rows.extend(("control", kind, prompt, answer) for prompt, answer in examples)
    rows.extend(("unknown", kind, prompt, None) for kind, prompt in _UNKNOWN)
    random.Random("unlabelled-prompts-v1").shuffle(rows)
    return [dict(task=task, kind=kind, prompt=prompt, target=target)
            for task, kind, prompt, target in rows]
