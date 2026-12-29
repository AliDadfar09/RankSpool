"""Check the new transfer split, validation selection and every paired count."""
from collections import Counter
from contextlib import redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

from examples import calendar_demo, checks, desk_task, transfer_v2 as v2

ROOT = Path(__file__).resolve().parents[1]
MODES = {"base", "direct", "distilled", "expanded", "hybrid", "rollback"}


def calendar_data():
    with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
        data = Path(tmp)
        calendar_demo.prepare(data)
        sets = {}
        for split in ("train", "valid", "test"):
            cases = []
            for line in (data / (split + ".jsonl")).read_text().splitlines():
                _, query, reply = json.loads(line)["messages"]
                cases.append((query["content"], json.loads(reply["content"])["action"]))
            sets[split] = cases
        return sets


class TransferV2Tests(unittest.TestCase):
    def test_fresh_balanced_disjoint_requests_and_controls(self):
        earlier = {q for rows in calendar_data().values() for q, _ in rows}
        earlier.update(q for split in ("train", "valid", "test") for q, _ in desk_task.cases(split))
        earlier.update(q for q, _ in checks.arithmetic() + checks.challenge())
        fresh = v2.fresh()
        self.assertTrue(set(v2.EVENTS).isdisjoint(calendar_demo.EVENTS))
        self.assertEqual(len(set(v2.EVENTS)), 24)
        for i, event in enumerate(v2.EVENTS):
            group = fresh[3 * i:3 * (i + 1)]
            self.assertEqual([label for _, label in group], list(calendar_demo.ACTIONS))
            self.assertTrue(all(event in query for query, _ in group))
        per_class = {"fresh": 24, "support": 8, "arithmetic": 12}
        for name, rows in {"fresh": fresh, **v2.controls()}.items():
            queries = {q for q, _ in rows}
            self.assertEqual(len(rows), len(queries))
            self.assertTrue(earlier.isdisjoint(queries))
            counts = Counter(y for _, y in rows)
            self.assertEqual(len(counts), 3)
            self.assertEqual(set(counts.values()), {per_class[name]})

    def test_validation_selection_and_control_settings(self):
        report = json.loads((ROOT / "results/transfer_v2.json").read_text())
        lock = report["frozen"]
        self.assertEqual(lock["teacher_fraction_on_rewrites"], v2.TEACHER_WEIGHT)
        self.assertEqual(lock["temperature"], v2.TEMPERATURE)
        self.assertEqual(lock["validation_cases"], 18)
        self.assertEqual(lock["seed"], v2.SEED)
        self.assertEqual(set(lock["weights"]), MODES - {"base", "rollback"})
        for mode, record in lock["settings"].items():
            scores = record["validation"]
            grid = [1.] if mode in ("direct", "distilled") else [.5, .75, 1.]
            self.assertEqual([s["strength"] for s in scores], grid)
            self.assertEqual(v2.choose_strength(scores), record["strength"])
        tied = [{"strength": 1, "loss": .4}, {"strength": .75, "loss": .4}]
        self.assertEqual(v2.choose_strength(tied), .75)

    def test_regrade_every_condition_and_reproduce_original_comparisons(self):
        report = json.loads((ROOT / "results/transfer_v2.json").read_text())
        previous = json.loads((ROOT / "results/transfer.json").read_text())
        for key in ("source", "target", "teacher_correct"):
            self.assertEqual(report[key], previous[key])
        for mode in ("base", "direct", "distilled", "rollback"):
            self.assertEqual(report["tasks"]["calendar"][mode], previous["tasks"]["calendar"][mode])
        self.assertTrue(report["rollback_logits_identical"])
        cases = {"fresh": v2.fresh(), "calendar": calendar_data()["test"], **v2.controls()}
        for task, rows in cases.items():
            labels = [label for _, label in rows]
            guesses = report["predictions"][task]
            self.assertEqual(set(guesses), MODES)
            self.assertEqual(guesses["base"], guesses["rollback"])
            self.assertEqual(report["tasks"][task]["cases"], len(rows))
            for mode, answers in guesses.items():
                with self.subTest(task=task, mode=mode):
                    self.assertTrue(set(answers) <= set(labels))
                    paired = list(zip(guesses["base"], answers, labels, strict=True))
                    metrics = {
                        "correct": sum(b == y for a, b, y in paired),
                        "fixed": sum(a != y == b for a, b, y in paired),
                        "broken": sum(a == y != b for a, b, y in paired),
                        "changed": sum(a != b for a, b, y in paired),
                    }
                    self.assertEqual(report["tasks"][task][mode], metrics)

    @unittest.skipUnless(importlib.util.find_spec("torch"), "optional CPU dependencies")
    def test_soft_labels_preserve_originals_and_blend_only_rewrites(self):
        import torch
        truth = torch.tensor([0, 2])
        logits = torch.tensor([[1., 5., 2.], [0., 0., 0.]])
        labels = v2.soft_targets(logits, truth)
        gold = torch.nn.functional.one_hot(truth, 3).float()
        torch.testing.assert_close(labels[:2], gold)
        torch.testing.assert_close(labels[2:], .75 * gold + .25 * (logits / 2).softmax(dim=1))
        torch.testing.assert_close(labels.sum(1), torch.ones(4))
        self.assertTrue(torch.equal(labels.argmax(1), truth.repeat(2)))
        with self.assertRaises(ValueError):
            v2.soft_targets(logits[:1], truth)
        with self.assertRaises(ValueError):
            v2.soft_targets(logits.fill_(float("nan")), truth)
