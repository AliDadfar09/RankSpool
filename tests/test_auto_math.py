"""Validate the math replacement and the dependency-free routing command."""

import io
import json
import unittest
from collections import Counter
from contextlib import redirect_stdout

from examples.math_practice import practice, TRAIN, VALID
from rankspool.cli import main
from rankspool.math_policy import SCALES, choose


class AutoMathTests(unittest.TestCase):
    def test_math_practice_is_reproducible_with_new_validation_prompts(self):
        seen = set()
        for split, count in (("train", TRAIN), ("valid", VALID)):
            rows = practice(split)
            self.assertEqual(rows, practice(split))
            self.assertEqual(len(rows), count)
            self.assertEqual(set(Counter(r["kind"] for r in rows)),
                             {"arithmetic", "algebra", "multistep", "word"})
            for row in rows:
                self.assertNotIn(row["prompt"], seen)
                seen.add(row["prompt"])
                self.assertEqual(row["target"], str(int(row["target"])))
        self.assertEqual(len(seen), TRAIN + VALID)
        with self.assertRaises(ValueError):
            practice("test")

    def report(self):
        scores = {k: dict(cases=50, valid=45, correct=20)
                  for k in ("base", "previous", *map(str, SCALES))}
        scores["1.0"]["correct"] = 32
        return dict(split="valid", scores=scores, scale=1.0)

    def test_no_promotion_on_ties_or_regressions(self):
        report = self.report()
        self.assertEqual(choose(report), "candidate")
        report["scores"]["previous"]["correct"] = 32
        self.assertEqual(choose(report), "previous")
        report["scores"]["previous"]["correct"] = 15
        report["scores"]["base"]["correct"] = 39
        self.assertEqual(choose(report), "previous")

    def test_refuses_tampering_or_test_labels(self):
        for changes in (dict(split="test"), dict(scale=0.03), dict(scores={}), dict(scale=True)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                choose(dict(self.report(), **changes))
        for bad in (dict(cases=53), dict(valid=15), dict(correct=True)):
            report = self.report()
            report["scores"]["previous"].update(bad)
            with self.assertRaises(ValueError):
                choose(report)

    def test_cli_does_not_require_a_model_or_an_existing_store(self):
        for text, expected in (("Solve 3x + 7 = 31", "math"),
                              ("Write Python solve(x) for x times 3 plus 5.", "python"),
                              ("Change my order from 8 mugs to 4. Return item and qty as JSON.", "json"),
                              ("Tell me about the history of mathematics", "unknown")):
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["route", text]), 0)
            route = json.loads(out.getvalue())
            self.assertEqual(route["task"], expected)
            self.assertTrue(route["reason"])
