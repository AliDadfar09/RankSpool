import unittest

from examples.skills_data import cases
from rankspool.arithmetic import solve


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
