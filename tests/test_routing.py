"""Development examples for the offline recognizer, independent of the new benchmark."""

import unittest

from rankspool.routing import Route, recognize


class RecognitionTests(unittest.TestCase):
    def check(self, expected, prompts):
        for prompt in prompts:
            with self.subTest(prompt=prompt):
                route = recognize(prompt)
                self.assertIsInstance(route, Route)
                self.assertEqual(expected, route.task, route.reason)
                self.assertTrue(route.reason.strip())

    def test_arithmetic_and_equations(self):
        self.check("math", [
            "8 + 7 * (9 - 4)", "What's −56 ÷ 7?", " 12 × 2 - 1 ", "7 x 6", "19 + 4 = ?",
            "Solve for x if 2x - 5 = 19", "If 21 = x + 10, what's x?",
            "Find the value of x in 32 = (x+5)*4.", "3x = 45", "x divided by 4 equals 11",
            "Find 25% of 400", "What is five percent of 360?", "What is 30 less 6?",
            "What’s the difference between 31 and 17?", "Subtract 13 from 47.",
            "Total of 3, 7 and 10?", "12 minus 31", "Half of 96", "What is 7+4? Don't explain.",
            "Solve 3x + 7 = 31", "What is seven times nine?", "3.5 * 8", "15% of 420",
            "Add nineteen to twenty.", "Increase 225 by 20 percent.", "six minus seventeen",
        ])

    def test_calculations_about_items_have_precedence_over_order_words(self):
        self.check("math", [
            "A bowl held 12 grapes. I ate 4. How many remain?",
            "I ordered 8 boxes of 3 vases. How many vases altogether?",
            "If I buy 5 pens for 4 dirhams each, what's the cost?",
            "Each room has 4 lights. There are 11 rooms. Find the total.",
            "I split 72 coins equally among 8 children. How much does each get?",
        ])

    def test_python_and_repairs(self):
        self.check("python", [
            "Implement solve(x) for 8x + 10.",
            "Return a Python function that doubles x and adds 7.",
            "def solve(x): return x + 2\nFix it so it triples x, then adds 2.",
            "Can you give me a one-line function for x * 11 - 2?",
            "Python one liner for solve(x), returning 5 minus x times 7.",
            "My function should multiply input by 9 then subtract 7.",
            "Write a Python function to double the input.",
            "solve(x) should return 15 - 3*x",
        ])

    def test_extract_and_revise_orders(self):
        self.check("json", [
            "Make an order for 7 notebooks.",
            "Pack 5 cables. Return item and quantity.",
            "Add 8 pens to my cart.",
            "Change the quantity of books from 6 to 12.",
            "Item and qty for my new order, earphones, 3 units.",
            "JSON only please. I wanted 8 bottles, change that to 10.",
            "Ship 6 towels instead of 2.",
            "Extract quantity and product from '14 mugs'.",
            "Update staplers from 14 to 9.",
            "I'd like 12 pens. Format as JSON.",
        ])

    def test_do_not_activate_on_mentions_or_other_tasks(self):
        self.check("unknown", [
            "What is Python?", "Explain Python's def solve(x): return x + 7",
            "What is JSON?", "Explain the difference between item and quantity.",
            "What is the Greek capital?", "What is the capital of Canada?",
            "Who won the 2-1 final in 2024?", "Remind me to leave at 11:30.",
            "Set up a meeting 2026-07-04.", "Can you send me 4 ideas for fun projects?",
            "Return a JSON object with fields name and age for someone 27 years old.",
            "Write a Python function for a list of 6 strings.", "How do I write solve(x) for x + 4?",
            "What is the order of operations in 7+4*3?", "What is the current order status?",
            "What's 2+2 in Java?", "Convert this data into a 3-row spreadsheet.",
            "What is 5+6? Show your work.", "Add a reminder for 4 hours from now.",
            "What is today's date? My last visit was 12/06/2025.",
            "What is the 2016-2018 record?", "Find pages 15-19 in the paper.",
            "What is 1/2 of the book about?", "3-6 PM is when we're open.",
        ])

    def test_ambiguous_or_unsupported_go_to_base(self):
        self.check("unknown", [
            "What is 8 - 5? Output the result in JSON.", "Order 2 hats and 3 coats.",
            "Is 3 + 2 = 6?", "Write solve(x) in Python, then send JSON with 2 pens.",
            "Compute x * x = 81", "Find x in x + y = 15.", "3.7 * 8", "x + 8",
            "Find the derivative of 7*x+2.", "Calculate 6² + 3", "What is x + 5?",
            "Implement solve(x, y) in Python for x + y.", "Python solve(x) returning x / 17",
            "Write Python solve(x) returning x+4. Also calculate 15+9.",
        ])

    def test_distinguishes_output_requests_from_subject_mentions(self):
        self.check("math", [
            "A JSON export had 150 rows. We removed 10. How many rows are left?",
            "The Python club made 21 badges and 32 pins. How many items in total?",
            "Please simplify (12 + 9) * 3 for me.",
        ])
        self.check("json", ["Return JSON for 7 chairs for our Python course."])
        self.check("python", ["Write a def named solve(x) that returns 9 minus 3 times x."])
        self.check("unknown", [
            "Write an email about my order of 3 chairs.",
            "I ordered 10 cups. How do I get a refund?",
        ])

    def test_decline_invalid_and_long_input(self):
        self.check("unknown", [None, 3, "\x00", "   ", "", "3+2" + " " * 1600])


if __name__ == "__main__":
    unittest.main()
