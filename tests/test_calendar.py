"""Offline tests. Run python -m unittest discover -s tests from the repo root."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from examples import calendar_demo as demo


class CalendarTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name)
        with redirect_stdout(io.StringIO()):
            demo.prepare(self.data)

    def rows(self, split):
        text = (self.data / f"{split}.jsonl").read_text(encoding="utf-8")
        return [json.loads(line)["messages"] for line in text.splitlines()]

    def test_reproducible_holdouts_and_protection(self):
        seen_pairs, seen_templates = set(), set()
        with redirect_stdout(io.StringIO()):
            demo.prepare(self.data)
        for split, count in (("train", 144), ("valid", 18), ("test", 48)):
            rows = self.rows(split)
            self.assertEqual(len(rows), count)
            for row in rows:
                self.assertEqual([m["role"] for m in row], ["system", "user", "assistant"])
            answers = [json.loads(row[2]["content"]) for row in rows]
            self.assertEqual({a["action"] for a in answers}, set(demo.ACTIONS))
            pairs = {(a["day"], a["event"]) for a in answers}
            templates = {t for group in demo.TEMPLATES[split] for t in group}
            self.assertTrue(seen_pairs.isdisjoint(pairs))
            self.assertTrue(seen_templates.isdisjoint(templates))
            seen_pairs.update(pairs)
            seen_templates.update(templates)
        path = self.data / "train.jsonl"
        path.write_text("mine", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            demo.prepare(self.data)
        self.assertEqual(path.read_text(encoding="utf-8"), "mine")

    def test_few_shot_and_exact_scores(self):
        rows = self.rows("test")
        answers = {row[1]["content"]: row[2]["content"] for row in rows}
        shots = [turn for row in self.rows("train")[:3] for turn in row[1:]]

        def predict(messages):
            self.assertEqual(messages[1:-1], shots)
            self.assertEqual(messages[-1]["role"], "user")
            return answers[messages[-1]["content"]]

        result = demo.score(self.data, predict, few_shot=3)
        self.assertEqual(result["exact"], 48)
        self.assertEqual(result["first_case"]["expected"], {
            "action": "move", "day": "Tuesday", "event": "call", "time": "16:00"
        })
        self.assertNotIn("first_error", result)

    def test_scores_reject_extra_text_duplicate_keys_and_unrequested_fields(self):
        outputs = iter([
            '{"time":"16:00","day":"Tuesday","event":"call","action":"move"}',
            '{"action":"move","action":"add"}',
            'Done! {}',
            '{"action":"cancel","day":"Tuesday","event":"call","time":null,"extra":1}',
            '{"action":"add","day":"wrong","event":"wrong","time":"wrong"}',
        ])
        report = demo.score(self.data, lambda _: next(outputs), limit=5)
        self.assertEqual(report["exact_rate"], 0.2)
        self.assertEqual(report["matching_fields"], dict(action=2, day=1, event=1, time=1))
        self.assertEqual(report["errors"], dict(invalid_json=2, wrong_keys=1, wrong_values=1))

    def test_local_inference_contract_without_mlx(self):
        with self.assertRaises(ValueError):
            demo.predictor(self.data, None)
        (self.data / "config.json").touch()
        with self.assertRaises(ValueError):
            demo.predictor(self.data, self.data)
        (self.data / "adapter_config.json").touch()
        (self.data / "adapters.safetensors").touch()
        mlx, sampling, tokenizer = Mock(), Mock(), Mock()
        mlx.load.return_value = (object(), tokenizer)
        modules = {"mlx_lm": mlx, "mlx_lm.sample_utils": sampling}
        with patch.dict(sys.modules, modules), patch.dict(os.environ):
            demo.predictor(self.data, self.data)([])
            self.assertEqual(os.environ["HF_HUB_OFFLINE"], "1")
            mlx.load.assert_called_once_with(str(self.data.resolve()), adapter_path=str(self.data.resolve()))
            sampling.make_sampler.assert_called_once_with(temp=0.0)
            tokenizer.apply_chat_template.assert_called_once_with(
                [], tokenize=True, add_generation_prompt=True, enable_thinking=False
            )
            mlx.generate.assert_called_once()
