"""Independent checks for the fixed, mixed routing test set. No model needed."""

import json
import re
import unittest
from collections import Counter

from examples import routing_holdout as data
from examples import skills_data, skills_extra
from examples.math_practice import practice
from examples.skills_eval import grade


class RoutingHoldoutTests(unittest.TestCase):
    def test_reproducible_full_set(self):
        rows = data.cases()
        self.assertEqual(Counter(r["task"] for r in rows),
                         dict(math=96, python=48, json=48, control=40, unknown=24))
        self.assertEqual(Counter(r["kind"] for r in rows), dict(
            arithmetic=24, algebra=24, multistep=24, word=24, write=24, repair=24,
            order=24, change=24, capital=20, opposite=20, ambiguous=8, unsupported=16))
        self.assertEqual(rows, data.cases())
        self.assertIsNot(rows[0], data.cases()[0])
        for row in rows:
            self.assertEqual(set(row), {"task", "kind", "prompt", "target"})
            if row["task"] == "unknown":
                self.assertIsNone(row["target"])
                continue
            self.assertTrue(grade(row["task"], row, row["target"])["correct"], row)
            if row["task"] == "control":
                self.assertTrue(row["target"].isalpha())

    def test_prompts_are_new_and_nonmath_answers_are_unseen(self):
        new = data.cases()
        old = [r for split in ("train", "valid") for r in practice(split)]
        for task in ("math", "python", "json", "control"):
            prior = [row for split in ("train", "valid", "test")
                     if task != "control" or split != "train"
                     for row in skills_data.cases(task, split)]
            prior += [row for split in ("check", "fresh") for row in skills_extra.cases(task, split)]
            old.extend(prior)
            if task != "math":
                targets = [row["target"] for row in new if row["task"] == task]
                self.assertEqual(len(set(targets)), len(targets))
                self.assertTrue(set(targets).isdisjoint(r["target"] for r in prior))

        def normalized(row):
            return re.sub(r"\s+", "", row["prompt"]).casefold().rstrip(".?!")

        questions = set(map(normalized, new))
        self.assertEqual(len(questions), len(new))
        self.assertEqual(questions.intersection(map(normalized, old)), set())

    def test_independent_calculations(self):
        # These expressions are independent of the authored integer targets.
        arithmetic = (
            67+85, 508+36, -18+61, 224+97, 427+183, -65-28,
            94-135, 908-119, 67-245, -17-23, 700-406, 80-(-27),
            18*29, 32*17, -24*13, 58*7, 54*16, 63*21,
            756/21, 924/14, -456/12, 960/32, 675/25, 828/9,
        )
        multi = (
            19+6*12, (19+6)*12, 91-12*8, (83-39)/4, 96/8+17, 11*(7-14),
            130-(49+97), 25*4-67, (101-5)/12, 9*12-4*17, -12+45-68, 120/5/3,
            3*(8+7)-63, (64/8+3)*9, (18+14)*(11-6), (75-19)/(12-5), 132-2*(31+9),
            -7*(4+5)+11, 21+112/7-45, 3*(4+2*5), 800-(72/3)*15, 6*7+8*9-13,
            (6+12)*5/3, (13-29)*(-6)+8,
        )
        word = (
            46+39, 135+47, 58+27, 23+19, 38+17, 112+39,
            93-38, 8-21, 245-68, 120-27, 80-47, 144-87,
            12*16, 35*6, 47*8, 18*24, 14*9, 28*5,
            156/12, 180/15, 189/7, 192/8, 270/9, 168/6,
        )
        for source, values in ((data._ARITHMETIC, arithmetic), (data._MULTISTEP, multi),
                               (data._WORD, word)):
            for (prompt, answer), actual in zip(source, values, strict=True):
                self.assertEqual(actual, answer, prompt)

    def test_equations_by_substitution(self):
        # Each residual is a nonconstant linear function of x.
        residuals = (
            lambda x: x+72-45, lambda x: x+97-160, lambda x: x-96-45, lambda x: 41-x-90,
            lambda x: x*14-490, lambda x: 13*x+169, lambda x: x/18-31, lambda x: x/11+23,
            lambda x: x+39+17, lambda x: 114-x-35, lambda x: 29*x-319, lambda x: x/7-29,
            lambda x: 4*x+7-59, lambda x: 5*x-16+51, lambda x: 7*x+30-16, lambda x: 9*x-22-113,
            lambda x: 2*(x+9)-54, lambda x: 3*(x-7)-42, lambda x: 7+x/4-18,
            lambda x: 20-3*x-50, lambda x: 2*x+14-(5*x-7), lambda x: 6*x-9-(2*x+55),
            lambda x: (x+8)/5-9, lambda x: -3*x+17-2,
        )
        for (prompt, answer), residual in zip(data._ALGEBRA, residuals, strict=True):
            self.assertEqual(residual(answer), 0, prompt)
            self.assertNotEqual(residual(answer+1), 0, prompt)

    def test_functions_and_order_references(self):
        rows = {row["prompt"].splitlines()[0]: row for row in data.cases()}
        for prompt, slope, intercept in data._WRITE + data._REPAIR:
            row = rows[prompt]
            expected = f"def solve(x): return ({slope})*x + ({intercept})"
            self.assertTrue(grade("python", row, expected)["correct"])
            if row["kind"] == "repair":
                broken = row["prompt"].splitlines()[1]
                result = grade("python", row, broken)
                self.assertEqual(result["reason"], "wrong_value")
        for prompt, item, quantity in data._ORDER + data._CHANGE:
            row = rows[prompt]
            self.assertIn(item, prompt.lower())
            counts = list(map(int, re.findall(r"\d+", prompt)))
            self.assertEqual(len(set(counts)), 1 if row["kind"] == "order" else 2)
            self.assertIn(quantity, counts)
            self.assertEqual(json.loads(row["target"]), {"item": item, "qty": quantity})
