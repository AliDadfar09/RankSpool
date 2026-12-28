"""Black-box tests of the offline answer graders."""

import unittest

from examples.skills_data import SKILLS, cases
from examples.skills_eval import grade


class GradingTests(unittest.TestCase):
    def check(self, skill, target, answer, reason):
        result = grade(skill, {"kind": "sample", "prompt": "test", "target": target}, answer)
        self.assertEqual(result, {"correct": reason == "ok", "valid": reason in ("ok", "wrong_value"),
                                  "reason": reason}, repr(answer))

    def test_math_is_numeric_but_requires_a_single_integer(self):
        self.check("math", "-7", "  -007\n", "ok")
        self.check("math", "8", "+8", "ok")
        self.check("math", "-7", "7", "wrong_value")
        for answer in ("-7.0", "2 - 9", "-7 oranges", "Answer: -7", "-7\n-7", "７", "--7"):
            self.check("math", "-7", answer, "invalid_format")
        self.check("math", "0", "9" * 33, "limit_exceeded")

    def test_json_schema_key_order_and_values(self):
        target = '{"item":"mugs","qty":1}'
        self.check("json", target, ' { "qty": 1, "item": "mugs" } ', "ok")
        self.check("json", target, '{"item":"Mugs","qty":1}', "wrong_value")
        self.check("json", target, '{"item":"mugs","qty":2}', "wrong_value")
        for token in ("true", "1.0", '"1"', "NaN", "Infinity", "null", "[]"):
            self.check("json", target, '{"item":"mugs","qty":' + token + "}", "invalid_format")
        for answer in ("[]", "{", '{"item":"mugs"}', target + "x", '```json\n' + target + '\n```',
                       '{"item":"mugs","qty":1,"other":false}', '{"item":"mugs","qty":9,"qty":1}',
                       r'{"item":"mugs","qty":9,"\u0071ty":1}'):
            self.check("json", target, answer, "invalid_format")

    def test_python_grades_behavior_across_signed_inputs(self):
        target = "def solve(x): return 3 - x * 4"
        for answer in ("def solve(x):\n    return -(x+x)*2 + 3",
                       "```python\ndef solve(x): return 3 + 4 * -x\n```",
                       "```\r\ndef solve(x): return 3 - (+x * 4)\r\n```"):
            self.check("python", target, answer, "ok")
        for expr in ("3", "3 + x * 4", "3 - x * 4 + x * (x - 1) * (x + 1)"):
            self.check("python", target, "def solve(x): return " + expr, "wrong_value")

    def test_python_rejects_other_statements_and_hidden_expressions(self):
        target = "def solve(x): return x"
        for answer in ("@callback()\n" + target, "import os\n" + target, target + "; print(x)",
                       "def solve(x=callback()): return x", "def solve(x: callback()): return x",
                       "def f(x): return x", "def solve(x, /): return x", "def solve(*x): return x",
                       "def solve(x): return", "def solve(x):\n    y = x\n    return y"):
            self.check("python", target, answer, "unsupported_syntax")
        for expr in ("callback()", "x.real", "x**99999999", "x//1", "x/1", "x if x else 0",
                     "True", "1.0", "'x'", "y", "[x][0]", "(lambda: x)()", "0 * callback()"):
            self.check("python", target, "def solve(x): return " + expr, "unsupported_syntax")
        self.check("python", target, "def solve(", "invalid_format")

    def test_rejects_excessive_input_literals_intermediates_and_nodes(self):
        prefix = "def solve(x): return "
        for expression in ("1048576", "*".join(["1048575"] * 7), "+".join(["x"] * 32)):
            self.check("python", prefix + "x", prefix + expression, "limit_exceeded")
        for skill in ("python", "math", "json", "control"):
            self.check(skill, "unused", " " * 1025, "limit_exceeded")
            self.check(skill, "unused", None, "invalid_format")

    def test_control_uses_the_whole_answer(self):
        self.check("control", "Paris", "\n PARIS ", "ok")
        self.check("control", "Buenos Aires", "Buenos AIRES", "ok")
        self.check("control", "cold", "hot", "wrong_value")
        self.check("control", "Paris", "Paris, France", "invalid_format")
        with self.assertRaises(ValueError):
            grade("typo", {"target": "oops"}, "oops")

    def test_every_reference_answer_passes(self):
        for split in ("train", "valid", "test"):
            skills = SKILLS if split == "train" else (*SKILLS, "control")
            for skill in skills:
                for case in cases(skill, split):
                    self.assertTrue(grade(skill, case, case["target"])["correct"], case)
