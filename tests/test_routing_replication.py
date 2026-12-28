"""Independent checks of authored references and overlap in the second test."""

import json
import re
import unittest
from collections import Counter

from examples import routing_holdout, routing_replication as data, skills_data, skills_extra
from examples.math_practice import practice
from examples.skills_eval import grade


class ReplicationTests(unittest.TestCase):
    def test_case_counts_and_targets(self):
        rows = data.cases()
        self.assertEqual(rows, data.cases())
        self.assertIsNot(rows[0], data.cases()[0])
        self.assertEqual(Counter(row["task"] for row in rows),
                         dict(math=48, python=24, json=24, control=16, unknown=16))
        self.assertEqual(Counter(row["kind"] for row in rows), dict(
            arithmetic=12, algebra=12, multistep=12, word=12, write=12, repair=12,
            order=12, change=12, capital=8, opposite=8, ambiguous=6, unsupported=10))
        for row in rows:
            self.assertEqual(set(row), {"task", "kind", "prompt", "target"})
            if row["task"] == "unknown":
                self.assertIsNone(row["target"])
            else:
                self.assertTrue(grade(row["task"], row, row["target"])["correct"], row)
                if row["task"] == "control":
                    self.assertTrue(row["target"].isalpha(), row)

    def test_disjoint_from_all_prior_generators(self):
        rows = data.cases()
        prior = routing_holdout.cases() + list(practice("train")) + list(practice("valid"))
        for task in ("math", "python", "json", "control"):
            prior.extend(row for split in ("train", "valid", "test")
                         if split != "train" or task != "control"
                         for row in skills_data.cases(task, split))
            prior.extend(row for split in ("check", "fresh")
                         for row in skills_extra.cases(task, split))

        def normalized(row):
            return re.sub(r"\s+", "", row["prompt"]).casefold().rstrip(".?!")

        prompts = set(map(normalized, rows))
        self.assertEqual(len(prompts), len(rows))
        self.assertFalse(prompts.intersection(map(normalized, prior)))
        targets = [r["target"] for r in rows if r["task"] in ("python", "json", "control")]
        self.assertEqual(len(targets), len(set(targets)))
        self.assertFalse(set(targets).intersection(r["target"] for r in prior))

    def test_integer_references(self):
        # Recalculate each prompt independently with ordinary arithmetic.
        arithmetic = (426+87, 379+88, -254+109, 305-664, 99-(-14), 401-123,
                      38*23, -42*11, 54*31, 702/13, 980/35, -832/16)
        algebra = (86+134, -35-47, 492/41, 27*24, 91-138, 186/(-6),
                   (111-15)/8, (46-81)/7, (5+11)*8, 95/5-4, (45-9)/(5-3), -8*3+17)
        multi = (39+16*5, (39+16)*5, 64-7*12, 280/7+25, 21*(17-23), (101+25)/9,
                 -51+43-19, 26*5-8*9, (120-24)/(9+7), (8+11)*4-102, 52-3*(7+8), 5*(13-4*6)+43)
        word = (138+72, 18+13, 33+9, 150-73, 84-19, 6-17, 18*13, 25*6, 42*12,
                168/14, 225/9, 132/11)
        for source, answers in ((data._ARITHMETIC, arithmetic), (data._ALGEBRA, algebra),
                                (data._MULTISTEP, multi), (data._WORD, word)):
            for (prompt, target), value in zip(source, answers, strict=True):
                self.assertEqual(value, target, prompt)

    def test_independent_function_and_order_specifications(self):
        rows = {r["prompt"].splitlines()[0]: r for r in data.cases()}
        # Independent slopes and intercepts taken from the natural descriptions.
        write = [(27, 6), (3, -72), (-4, 68), (31, 8), (26, -17), (-29, 12),
                 (12, 71), (30, -9), (-2, 65), (32, 15), (28, -14), (-25, 16)]
        repair = [(26, 5), (4, -74), (-30, 18), (9, 67), (25, -16), (-8, 71),
                  (29, 4), (33, -11), (-27, 9), (2, 78), (31, -19), (-6, 79)]
        for spec, (a, b) in zip(data._WRITE + data._REPAIR, write + repair, strict=True):
            row = rows[spec[0]]
            self.assertTrue(grade("python", row, f"def solve(x): return ({a})*x + ({b})")["correct"])
            if row["kind"] == "repair":
                broken = row["prompt"].splitlines()[1]
                self.assertEqual(grade("python", row, broken)["reason"], "wrong_value")
        # The revised quantity sometimes comes first and sometimes last.
        positions = [0]*12 + [1, 1, 0, 1, 0, 0, 0, 1, 1, 1, 0, 0]
        for spec, index in zip(data._ORDER + data._CHANGE, positions, strict=True):
            row = rows[spec[0]]
            numbers = list(map(int, re.findall(r"\d+", spec[0])))
            self.assertEqual(len(set(numbers)), 1 if row["kind"] == "order" else 2)
            obj = json.loads(row["target"])
            self.assertIn(obj["item"], row["prompt"])
            self.assertEqual(obj["qty"], numbers[index])
