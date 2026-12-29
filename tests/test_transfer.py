"""Verify transfer accounting, split isolation and the negative outcome."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CPU = all(importlib.util.find_spec(k) for k in ("torch", "transformers", "safetensors"))


class TransferTests(unittest.TestCase):
    def test_report_consistency_and_rollback(self):
        report = json.loads((ROOT / "results/transfer.json").read_text())
        self.assertNotEqual(report["source"]["model_id"], report["target"])
        self.assertTrue(report["rollback_logits_identical"])
        for task in report["tasks"].values():
            self.assertEqual(task["base"], task["rollback"])
            for mode in ("direct", "distilled", "support", "joint"):
                score = task[mode]
                self.assertEqual(task["base"]["correct"] + score["fixed"] - score["broken"],
                                 score["correct"])
                self.assertLessEqual(score["fixed"] + score["broken"], score["changed"])
                self.assertLessEqual(score["changed"], task["cases"])
        calendar = report["tasks"]["calendar"]
        self.assertLess(calendar["distilled"]["correct"], calendar["base"]["correct"])
        self.assertLess(calendar["distilled"]["correct"], calendar["direct"]["correct"])

    @unittest.skipUnless(CPU, "optional CPU runtime")
    def test_new_teacher_prompts_disjoint_from_every_calendar_split(self):
        from examples.transfer import bridge, calendar_cases, calendar_demo
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            calendar_demo.prepare(data)
            train = list(calendar_cases(data, "train"))
            changed = list(bridge(train))
            self.assertEqual([c for _, c in changed], [c for _, c in train])
            other = {q for split in ("train", "valid", "test") for q, _ in calendar_cases(data,split)}
            self.assertEqual(len({q for q, _ in changed}), 144)
            self.assertFalse(other & {q for q, _ in changed})
