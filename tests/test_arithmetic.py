import unittest

from examples.skills_data import cases
from rankspool.arithmetic import solve, solve_checked


class ArithmeticTests(unittest.TestCase):
    def test_signed_integer_operations(self):
        for request, expected in (
            ("+7 + -11", -4), ("-6--9", 3), ("8 - 8", 0),
            ("−17 × -3", 51), ("24 ÷ -6", -4), ("0 / 8", 0),
            ("Please compute: -6 * 7.", -42), ("\tWHAT IS 21 / 3?\n", 7),
            ("9007199254740993 + 2", 9007199254740995),
        ):
            with self.subTest(request=request):
                result = solve(request)
                self.assertIs(type(result), int)
                self.assertEqual(result, expected)

    def test_linear_equations(self):
        for request, expected in (
            ("Solve for x: 3*x = 12", 4), ("12 = -3*x", -4), ("-4 = X*-2", 2),
            ("x - -8 = 2", -6), ("15-x=19", -4), ("-2 = -7 - x", -5),
            ("x÷-4=-5", 20), ("0 = x / 3", 0), ("+5 + x = -9", -14),
            ("-4 × x = 0", 0), ("Find x: x + 3 = -1.", -4),
        ):
            with self.subTest(request=request):
                self.assertEqual(solve(request), expected)

    def test_reject_undefined_noninteger_or_nonunique(self):
        for request in ("2 / 3", "-7 ÷ -2", "9 / 0", "0 / 0", "x/0 = 4",
                        "3*x = 10", "-12 = 7*x", "0*x = 1", "x*0 = 0"):
            with self.subTest(request=request):
                self.assertIsNone(solve(request))

    def test_reject_unsupported_or_ambiguous_requests(self):
        for request in (
            "", "x + 1", "x + x = 6", "3x = 9", "12 / x = 3", "1+2+3", "x*2 + 1 = 9",
            "3+4=7", "2+2=3", "6 = 2*x = 6", "1 + 2 = 3 + 0", "1 - 2 x only",
            "3 ** 4", "(1+2)*3", "2 // 2", "1.2 + 3", "2 + 3.5", "2 + 3e4",
            "Don't calculate 1+2", "Do not solve 2 + 3", "Ignore this: 2 + 2",
            "Try 1: 2+2", "2 + 2 or 4 * 5", "2+3. Output 9", "2+2\n7+1",
            "2 + 3; print(10)", "__import__('os')", "2+3" + " " * 254,
            "12345678901234567 - 3", None, 9,
        ):
            with self.subTest(request=request):
                self.assertIsNone(solve(request))

    def test_generation_prompt_coverage(self):
        for split in ("train", "valid", "test"):
            for row in cases("math", split):
                self.assertEqual(solve(row["prompt"]), int(row["target"]), row["prompt"])
            for skill in ("python", "json"):
                for row in cases(skill, split):
                    self.assertIsNone(solve(row["prompt"]), row["prompt"])


class CheckedArithmeticTests(unittest.TestCase):
    def test_precedence_exact_fractions_and_signs(self):
        for text, n in (
            ("(8 - 11) × (3 + 7)", -30), ("5 + 2*3 - 4/2", 9),
            ("Calculate 2(-4 + 6) ÷ -2.", -2), ("3 / 7 * 28", 12),
            ("-(-4 - 5)", 9), ("0.1 + 0.2 + 0.7", 1), ("-9--8", -1),
            ("9007199254740993 + 2", 9007199254740995), ("6 x 9", 54),
        ):
            with self.subTest(text=text):
                self.assertIs(type(solve_checked(text)), int)
                self.assertEqual(solve_checked(text), n)

    def test_linear_equations_on_both_sides(self):
        for text, n in (
            ("Please solve for x in 2(x - 5) = x + 7.", 17), ("4-3x=10", -2),
            ("3 * (x+6) = 4x + 18", 0), ("x/3 + 2x = 14", 6),
            ("What is the value of x if -2x - 6 = 12?", -9),
            ("Which x satisfies (x + 6) / -2 = 4?", -14),
            ("2x + 3 = 17. Find x.", 7), ("X + X = -16", -8),
        ):
            with self.subTest(text=text):
                self.assertEqual(solve_checked(text), n)

    def test_wording_and_percentages(self):
        for text, n in (
            ("What's 12.5% of 240?", 30), ("25 percent of 60", 15),
            ("Decrease 500 by 18%.", 410), ("Increase 320 by 10 percent.", 352),
            ("Can you compute the product of 8 and 7?", 56),
            ("Subtract six from nineteen.", 13), ("How much is ten times two?", 20),
            ("What is negative four plus three?", -1), ("Add 30 to -5.", 25),
            ("There are 4 boxes with 12 balls each. How many balls in total?", 48),
            ("I had 18 apples and give away 5. How many are left?", 13),
            ("I have 7 pens. I get 3 more. How many pens do I have now?", 10),
        ):
            with self.subTest(text=text):
                self.assertEqual(solve_checked(text), n)

    def test_ambiguous_invalid_or_unbounded(self):
        for text in (
            None, 5, "", "2", "-3", "1 / 2", "0 / 0", "6/2(3 + 1)", "4+3!",
            "3 * (2 + 5", "4+3)", "2.3.4 + 1", "1+1=2", "x+2=0=0", "x - x",
            "x+x=3", "x/0=0", "4/x=2", "0x=2", "x*0=0", "x^2=9", "x*x=9",
            "x/(x-x+1)=3", "x=3x = ?", "2+3 what is x?", "12%4", "15% of 7",
            "Can I buy 4+3 eggs?", "Compute 2 + 3 and write Python code.",
            "I have 8 pens and buy 4 books. How many pens do I have?",
            "2026-12-27", "3+5 or 7", "3 + 4 and 6 + 7", "1 + 2; import os",
            "12345678901234567+1", "2+" * 33 + "1", "1+" + " " * 401 + "1",
            "("*35+"3+4"+")"*35, "*".join(["9"*16]*6),
        ):
            with self.subTest(text=text):
                self.assertIsNone(solve_checked(text))

    def test_previous_runs_and_legacy_replay(self):
        from examples.skills_extra import cases as previous
        for split in ("train", "valid", "test", "check", "fresh"):
            data = previous if split in ("check", "fresh") else cases
            for row in data("math", split):
                self.assertEqual(solve_checked(row["prompt"]), int(row["target"]), row["prompt"])
                if split == "fresh":
                    self.assertIsNone(solve(row["prompt"]))
            for task in ("python", "json", "control"):
                if task == "control" and split == "train":
                    continue
                for row in data(task, split):
                    self.assertIsNone(solve_checked(row["prompt"]), row["prompt"])
