"""Independent checks for the fixed language challenge and private-input report."""

import json
import re
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from examples import measure_languages as benchmark
from examples import routing_holdout, routing_replication, skills_data, skills_extra
from examples.math_practice import practice
from examples.skills_eval import grade


class LanguageCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = benchmark.load_cases(benchmark.DEFAULT)

    def test_balance_and_no_prompt_reuse(self):
        for lang in ("en", "ar", "es", "fr"):
            self.assertEqual(Counter(r["task"] for r in self.cases if r["language"] == lang),
                             dict(math=8, python=3, json=3, unknown=10))
        self.assertEqual(len(self.cases), 96)
        old = routing_holdout.cases() + routing_replication.cases()
        for split in ("train", "valid"):
            old.extend(practice(split))
        for task in ("math", "python", "json", "control"):
            for split in ("train", "valid", "test"):
                if split != "train" or task != "control":
                    old.extend(skills_data.cases(task, split))
            for split in ("check", "fresh"):
                old.extend(skills_extra.cases(task, split))

        def key(row):
            return re.sub(r"\s+", "", row["prompt"]).casefold().rstrip("?.؟!")

        prompts = set(map(key, self.cases))
        self.assertEqual(len(prompts), 96)
        self.assertFalse(prompts.intersection(map(key, old)))

    def test_arithmetic_references(self):
        expected = [
            17*13, 126*2, 352/8, -60/6-2, 210-8*23+6, 24*3, 80-29, 15*4-3,
            84/7+5, 39-72, 345/5, (63+14)/7, 18*13, (23+4)*3, 25-11, 43+58,
            117+45, 240/12, (50-14)/9, 250*18/100, (30-17)*6, -36-19, 6*12, 920/2,
            63-94, 24*9, (42+6)/8, 632/4, 120/5, (23+27)*12, 64+57, 172*4,
        ]
        self.assertEqual([int(r["target"]) for r in self.cases if r["task"] == "math"], expected)

    def test_function_and_order_references(self):
        affine = [(-19, 42), (8, -63), (1, 29), (6, -39), (-1, 31), (2, 9),
                  (12, 36), (-17, 27), (1, 31), (14, -33), (-11, 74), (1, 82)]
        functions = [r for r in self.cases if r["task"] == "python"]
        for row, (a, b) in zip(functions, affine, strict=True):
            answer = f"def solve(x): return ({a})*x + ({b})"
            self.assertTrue(grade("python", row, answer)["correct"], row)
        for row in self.cases:
            if row["task"] == "json":
                target = json.loads(row["target"])
                self.assertIn(target["item"], row["prompt"])
                self.assertEqual(target["qty"], int(re.findall(r"\d+", row["prompt"])[-1]))

    def test_aggregate_evidence_and_no_prompt_leakage(self):
        report = benchmark.evaluate(benchmark.DEFAULT)
        routes = report["routes"]
        self.assertEqual(routes["cases"], 96)
        self.assertGreaterEqual(routes["correct"], 81)
        self.assertGreaterEqual(routes["confusion"]["unknown"]["unknown"], 38)
        self.assertGreaterEqual(routes["checked"], 23)
        self.assertFalse(routes["wrong_checks"])
        self.assertNotIn(self.cases[0]["prompt"], json.dumps(report))
        self.assertEqual(sum(r["correct"] for r in report["languages"].values()), routes["correct"])

    def test_untrusted_inputs_fail_without_echoing_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cases.jsonl"
            valid = dict(prompt="my private question", task="unknown", language="en", target=None)
            for bad in (
                [valid, valid], [dict(valid, task="sql")], [dict(valid, target="4")],
                [dict(valid, prompt="  ")], [dict(valid, language="en/../")],
                [dict(valid, task="math", target="1/2")],
                [dict(valid, task="python", target="import os")],
                [dict(valid, task="json", target='{"item":"pens","qty":true}')],
            ):
                with self.subTest(rows=bad):
                    path.write_text("".join(json.dumps(r) + "\n" for r in bad))
                    with self.assertRaisesRegex(ValueError, "^Invalid or duplicate labelled request on line [12]$"):
                        benchmark.load_cases(path)
            path.write_text(json.dumps(valid) + "\n")
            report = benchmark.evaluate(path)
            self.assertEqual(report["routes"]["correct"], 1)
            self.assertNotIn(valid["prompt"], json.dumps(report))

    def test_input_drift_discards_evaluation(self):
        with patch.object(benchmark, "fingerprints", side_effect=[{"v": 1}, {"v": 2}]):
            with self.assertRaisesRegex(ValueError, "changed during evaluation"):
                benchmark.evaluate(benchmark.DEFAULT)
