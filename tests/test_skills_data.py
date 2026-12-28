"""Validate every generated example without importing an inference runtime."""

import json
import operator
import re
import unittest
from fractions import Fraction

from examples import skills_data as data


class SkillsDataTests(unittest.TestCase):
    def test_reproducible_balanced_holdouts(self):
        sizes = {"train": 1008, "valid": 48, "test": 96}
        for skill in (*data.SKILLS, "control"):
            prompts, targets = set(), set()
            for split, n in ({"valid": 30, "test": 30} if skill == "control" else sizes).items():
                rows = data.cases(skill, split)
                self.assertEqual(rows, data.cases(skill, split))
                self.assertEqual(len(rows), n)
                kinds = {row["kind"] for row in rows}
                self.assertEqual(len(kinds), 2)
                for a, b in zip(rows[::2], rows[1::2], strict=True):
                    self.assertEqual({a["kind"], b["kind"]}, kinds)
                for row in rows:
                    self.assertNotIn(row["prompt"], prompts)
                    prompts.add(row["prompt"])
                    self.assertNotIn(row["target"], targets)
                    if skill == "control":
                        self.assertRegex(row["target"], r"^[A-Za-z]+$")
                answers = {row["target"] for row in rows}
                if skill != "math":
                    self.assertEqual(len(answers), n)
                targets.update(answers)
        for templates in data._PROMPTS.values():
            phrases = [phrase for group in templates.values() for phrase in group]
            self.assertEqual(len(phrases), len(set(phrases)))

    def test_math_by_substitution(self):
        ops = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv}
        for split in ("train", "valid", "test"):
            for row in data.cases("math", split):
                lhs, op, rhs, result = re.search(
                    r"(x|\d+) ([+*/-]) (\d+)(?: = (\d+))?", row["prompt"]
                ).groups()
                self.assertRegex(row["target"], r"^-?\d{1,3}$")
                self.assertEqual(lhs == "x", row["kind"] == "algebra")
                x = Fraction(row["target"] if lhs == "x" else lhs)
                self.assertEqual(ops[op](x, Fraction(rhs)), Fraction(result or row["target"]))

    def test_python_contract_and_bug(self):
        for split in ("train", "valid", "test"):
            for row in data.cases("python", split):
                code = row["target"]
                self.assertRegex(code, r"^def solve\(x\): return (x \* \d+ [+-] \d+|\d+ - x \* \d+)$")
                expression = code.split("return ")[1]
                words = expression.replace("*", "times").replace("+", "plus").replace("-", "minus")
                if not words.startswith("x"):
                    words = re.sub(r"x times (\d+)", r"\1 times x", words)
                self.assertIn(words, row["prompt"])
                if row["kind"] == "repair":
                    broken = row["prompt"].splitlines()[-1]
                    self.assertIn(broken, (code.replace("*", "+"), code.replace("*", "-")))

    def test_json_contract(self):
        for split in ("train", "valid", "test"):
            for row in data.cases("json", split):
                answer = json.loads(row["target"])
                self.assertEqual(set(answer), {"item", "qty"})
                self.assertIn(answer["item"], row["prompt"])
                self.assertIs(type(answer["qty"]), int)
                numbers = re.findall(r"\d+", row["prompt"])
                self.assertEqual(len(set(numbers)), 2 if row["kind"] == "change" else 1)
                final_first = "instead of" in row["prompt"] or ", not " in row["prompt"]
                self.assertEqual(str(answer["qty"]), numbers[0 if final_first else -1])

    def test_invalid_requests(self):
        for query in (("control", "train"), ("math", "dev"), ("other", "train")):
            with self.assertRaises(ValueError):
                data.cases(*query)
