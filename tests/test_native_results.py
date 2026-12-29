"""Regrade the recorded MLX responses without a model or GPU."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from examples import calendar_demo, native_mlx

RESULTS = Path(__file__).resolve().parents[1] / "results"


class NativeResultsTests(unittest.TestCase):
    def test_recorded_native_attachments(self):
        reports = json.loads((RESULTS / "native_attachments.json").read_text())
        self.assertEqual(set(reports), {"attach", "composed"})
        for key, report in reports.items():
            checked = report["attachment"]
            self.assertTrue(checked["finite_forward"] and report["rolled_back"])
            self.assertEqual(checked["matched_tensors"], 2)
            self.assertEqual(checked["max_absolute_difference"], 0)
            self.assertEqual(checked["dtype_changes"], {})
            target = "model.layers.{}.mlp.down_proj.".format(report["layers"] - 1)
            rank = 4 if key == "attach" else 8
            self.assertEqual(report["shapes"][target + "lora_a"][1], rank)
            self.assertEqual(report["shapes"][target + "lora_b"][0], rank)

    def test_native_json_reports_from_raw_answers(self):
        report = json.loads((RESULTS / "native_calendar.json").read_text())
        self.assertEqual(report["settings"], native_mlx.TRAIN)
        self.assertEqual(report["training"]["steps"], 150)
        self.assertEqual(report["trial"]["steps"], 2)
        self.assertLessEqual(report["trial"]["peak_mlx_bytes"], 8 * 2**30)
        self.assertEqual(report["manifest"]["model_id"], report["model_id"])
        answers = report["answers"]
        self.assertEqual(set(answers), {"base", "three_shot", "adapter", "rollback"})
        self.assertEqual(answers["base"], answers["rollback"])
        self.assertTrue(report["results"]["rollback_identical"])
        self.assertEqual(report["results"]["attachment"]["matched_tensors"], 24)
        with tempfile.TemporaryDirectory() as temp, redirect_stdout(io.StringIO()):
            data = Path(temp)
            calendar_demo.prepare(data)
            for name, outputs in answers.items():
                self.assertEqual(len(outputs), 48)
                it = iter(outputs)
                score = calendar_demo.score(data, lambda messages: next(it),
                                            few_shot=3 if name == "three_shot" else 0)
                recorded = report["results"][name].copy()
                self.assertGreater(recorded.pop("seconds"), 0)
                self.assertGreater(recorded.pop("peak_mlx_bytes"), 0)
                self.assertEqual(score, recorded)
