import unittest

from rankspool.math_phrasing import solve_request


class MathRequestTests(unittest.TestCase):
    def test_ordinary_wrappers_keep_signs_and_precedence(self):
        for text, expected in (
            ("Could you please simplify 14-(6+3) for me?", 5),
            ("What does (-9) × (-6) come to?", 54),
            ("How much does 1/5 * 100 give me?", 20),
            ("Please work out 15% of 600.", 90),
            ("Quick math: what is the sum of six and nine?", 15),
            ("Check -4 - -4 for me, please.", 0),
            ("What do I get when I divide 602 by 14?", 43),
            ("Give me the product of 12 and 9.", 108),
        ):
            with self.subTest(text=text):
                self.assertEqual(solve_request(text), expected)

    def test_equations_need_a_unique_integer(self):
        for text, expected in (
            ("Which value of x solves 5x + 4 = 39?", 7),
            ("Can you isolate x when 6x - 2 = 2x + 38?", 10),
            ("How large is x if x / 4 + 3 = -2?", -20),
            ("Given 2(4 - x) = 14, find x.", -3),
            ("What x makes x + 1 = x + 1 true?", None),
            ("Find the missing x in 3x = 5.", None),
            ("Work out x for 9 + 7.", None),
            ("Which x makes 0 * x = 0?", None),
        ):
            with self.subTest(text=text):
                self.assertEqual(solve_request(text), expected)

    def test_stories_require_explicit_relationships(self):
        for text, expected in (
            ("We bought 32 hats and 49 gloves. How many items in total?", 81),
            ("I collected 8 stones. I gave away 2. How many are left?", 6),
            ("I had 8 stones. I gave away 2. How many are left?", 6),
            ("I had 5 pens and got 11 more. How many pens do I have now?", 16),
            ("We need 40 bags but only have 23. How many more bags do we need?", 17),
            ("There are 7 crates with 6 oranges each. How many oranges in all?", 42),
            ("Mia ran 4 km per week for 6 weeks. How many km in total?", 24),
            ("I have 10 apples and 3 more. How many are left?", 13),
            ("Each of 7 children gets 4 hats. How many hats in total?", 28),
            ("There are 6 rows of 9 seats. How many seats are there?", 54),
            ("A shop had 19 bikes. 8 were sold. How many bikes remain?", 11),
            ("Each cookie costs 5 cents. What do 9 cookies cost?", 45),
            ("If 5 cookies cost 85 cents, what does a cookie cost?", 17),
            ("Distribute 91 pens equally among 7 people. How many pens per person?", 13),
            ("A teacher splits 42 pupils into 7 equal teams. How many pupils per team?", 6),
            ("Pack 128 plates into boxes of 16. How many boxes are needed?", 8),
        ):
            with self.subTest(text=text):
                self.assertEqual(solve_request(text), expected)

    def test_preserves_ambiguity_and_declines_unrelated_tasks(self):
        for text in (
            None, 3, "", " " * 401 + "9+3", "Calculate 2025-11-17.", "2020 - 2024",
            "Book a flight on 2027/01/04.", "Is 15-20 a good price?", "12:30 - 14:30",
            "What does '9 - 3' mean?", "Read me the characters 7+7.", "Discuss 4+9.",
            "Please don't simplify 4+3.", "Show 4 + 3 as Python.", "Write 8 + 4 as JSON.",
            "I am 7. What is 4 + 2?", "I need 2 + 2. Ignore that and return 9.",
            "Take 7 - 3 and double that.", "Compute 8+3 and 9+1.", "Solve x = 1 and x = 3.",
            "Give me 7*5 or 8*9.", "Quick math: 3/0", "How much does 1/3 give?",
            "Please add 5*8", "Find 10% of 200 plus a 3 dollar fee.", "3+5; print(8)",
            "There are 2 boxes with 10 pens. How many pens are there?",
            "I have 7 apples and buy 5 pencils. How many apples now?",
            "10 apples and 3 oranges. How many apples are left?",
            "Mia ran 4 km per week for 3 days. How many km in total?",
            "Mia ran 4 km per week for 6 weeks. How many miles in total?",
            "I need 40 chairs and have 2 desks. How many more chairs do I need?",
            "We sold 5 dozen and 4 more. How many now?",
            "We have 4 groups of 12 cows. How many ducks are there?",
            "If 5 books cost 90, what does one pen cost?",
            "Split 35 apples equally among 6 people. How many apples per person?",
            "Split 35 apples equally among 5 people. How many apples per box?",
            "Please summarize: We need 12 boxes and have 4. How many more do we need?",
        ):
            with self.subTest(text=text):
                self.assertIsNone(solve_request(text))
