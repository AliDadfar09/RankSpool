"""Validate both supplemental sets and check them against the original examples."""

import json
import operator
import re
import unittest
from collections import Counter
from fractions import Fraction

from examples.skills_data import SKILLS, cases as original
from examples.skills_eval import _behavior, grade
from examples.skills_extra import cases


def signature(skill, target):
    if skill == "math":
        return int(target)
    if skill == "python":
        return _behavior(target)
    if skill == "json":
        return tuple(sorted(json.loads(target).items()))
    return target.casefold()


class ExtraSkillsTests(unittest.TestCase):
    def test_disjoint_prompts_and_semantic_targets(self):
        for skill in (*SKILLS, "control"):
            existing = ("valid", "test") if skill == "control" else ("train", "valid", "test")
            old = [row for split in existing for row in original(skill, split)]
            prompts = {r["prompt"] for r in old}
            answers = {signature(skill, r["target"]) for r in old}
            for split, size, controls in (("check", 32, 16), ("fresh", 64, 24)):
                rows = cases(skill, split)
                self.assertEqual(len(rows), controls if skill == "control" else size)
                self.assertEqual(rows, cases(skill, split))
                kinds = {r["kind"] for r in old}
                for a, b in zip(rows[::2], rows[1::2], strict=True):
                    self.assertEqual({a["kind"], b["kind"]}, kinds)
                for row in rows:
                    self.assertEqual(set(row), {"kind", "prompt", "target"})
                    self.assertTrue(grade(skill, row, row["target"])["correct"], row)
                    self.assertNotIn(row["prompt"], prompts)
                    prompts.add(row["prompt"])
                    answer = signature(skill, row["target"])
                    self.assertNotIn(answer, answers)
                    answers.add(answer)
                    if skill == "control":
                        self.assertRegex(row["target"], r"^[A-Za-z]+$")

    def test_math_balanced_operations_and_exact_solutions(self):
        ops = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv}
        for split in ("check", "fresh"):
            rows = cases("math", split)
            counts = Counter()
            for row in rows:
                lhs, op, rhs, result = re.search(
                    r"(x|\d+) ([+*/-]) (\d+)(?: = (\d+))?", row["prompt"]
                ).groups()
                self.assertEqual(lhs == "x", row["kind"] == "algebra")
                self.assertEqual(lhs == "x", result is not None)
                self.assertRegex(row["target"], r"^-?\d{1,3}$")
                x = Fraction(row["target"] if lhs == "x" else lhs)
                self.assertEqual(ops[op](x, Fraction(rhs)), Fraction(result or row["target"]))
                counts[row["kind"], op] += 1
            self.assertEqual(len(counts), 8)
            self.assertEqual(set(counts.values()), {len(rows) // 8})

    def test_python_descriptions_and_actual_faults(self):
        for split in ("check", "fresh"):
            for row in cases("python", split):
                target = row["target"]
                self.assertRegex(target, r"^def solve\(x\): return (x \* \d+ [+-] \d+|\d+ - x \* \d+)$")
                first, second = re.findall(r"\d+", target)
                if "return x" in target:
                    op = "add" if "+" in target else "subtract"
                    words = f"multiply x by {first}, then {op} {second}"
                else:
                    words = f"subtract {second} times x from {first}"
                self.assertIn(words, row["prompt"])
                lines = row["prompt"].splitlines()
                if row["kind"] == "repair":
                    self.assertEqual(len(lines), 2)
                    self.assertIn(lines[1], (target.replace("*", "+"), target.replace("*", "-")))
                    self.assertEqual(grade("python", row, lines[1])["reason"], "wrong_value")
                else:
                    self.assertEqual(len(lines), 1)

    def test_json_orders_and_corrections_in_both_directions(self):
        for split in ("check", "fresh"):
            positions = Counter()
            for row in cases("json", split):
                answer = json.loads(row["target"])
                self.assertEqual(set(answer), {"item", "qty"})
                self.assertIn(answer["item"], re.findall(r"[A-Za-z]+", row["prompt"]))
                numbers = list(map(int, re.findall(r"\d+", row["prompt"])))
                self.assertEqual(len(set(numbers)), 2 if row["kind"] == "change" else 1)
                final_first = any(s in row["prompt"] for s in ("in place of", "rather than"))
                self.assertEqual(answer["qty"], numbers[0 if final_first else -1])
                if row["kind"] == "change":
                    positions[final_first] += 1
            self.assertEqual(positions[True], positions[False])

    def test_only_supplementary_splits(self):
        for skill, split in (("math", "train"), ("json", "test"), ("other", "fresh")):
            with self.assertRaises(ValueError):
                cases(skill, split)
