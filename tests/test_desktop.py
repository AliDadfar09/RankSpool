"""Local JSON worker, model-specific state and optional Qwen comparison."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rankspool.desktop import Desktop, UI, respond
from rankspool.package import model_id


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.model = self.root / "model"
        self.model.mkdir()
        for name in ("model.safetensors", "tokenizer.json"):
            (self.model / name).write_bytes(b"{}")
        (self.model / "config.json").write_text('{"model_type":"qwen3"}')
        self.home = self.root / "home"
        self.run = self.root / "trial"
        self.studio = Desktop(self.home, self.model, self.run)

    def test_read_only_startup_and_routes_need_no_runtime(self):
        state = self.studio.handle({"action": "state"})
        self.assertEqual(state["id"], model_id(self.model))
        self.assertEqual(state["history"], [])
        self.assertFalse(self.home.exists())
        self.assertTrue(state["can_prepare"])
        self.assertFalse(state["ready"])
        for bad in ('{}', 'not json', '{"action":"shell"}', '{"action":"route","prompt":" "}'):
            self.assertIn("error", json.loads(respond(self.studio, bad)))
        for question, expected in (("Solve 3x + 7 = 31", "8"), ("احسب ٧ + ٥", "12")):
            action = json.dumps({"action": "route", "prompt": question})
            self.assertEqual(json.loads(respond(self.studio, action))["result"]["exact"], expected)
        self.assertIsNone(self.studio.runtime)

    def test_mismatched_model_cannot_reuse_training(self):
        for name in ("auto/validation.json", "checked/valid.json", "checked/resolved/plan.json",
                     "auto/math/skill.json"):
            path = self.run / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"model_id": "0" * 64}))
        state = self.studio.state()
        self.assertFalse(state["ready"])
        self.assertFalse(state["can_prepare"])
        self.assertTrue(state["warnings"])
        with self.assertRaisesRegex(ValueError, "Prepare automatic skills"):
            self.studio.compare("2+2", "auto")
        self.assertIsNone(self.studio.runtime)
        with patch("subprocess.Popen") as start:
            with self.assertRaisesRegex(ValueError, "already exists"):
                self.studio.prepare()
            start.assert_not_called()

    def test_incomplete_model_does_not_block_recovery(self):
        original = self.studio.state()
        invalid = self.root / "invalid"
        invalid.mkdir()
        self.studio = Desktop(self.home, invalid, self.run)
        self.assertTrue(self.studio.state()["warnings"])
        state = self.studio.handle({"action":"model", "path":str(self.model)})
        self.assertEqual(state, original)
        with self.assertRaises(ValueError):
            self.studio.handle({"action":"model", "path":str(invalid)})
        self.assertEqual(self.studio.state(), original)

    def test_no_automatic_cpu_training_or_comparison_for_4bit_model(self):
        (self.model / "config.json").write_text('{"model_type":"qwen3","quantization":{"bits":4}}')
        self.assertFalse(self.studio.state()["can_prepare"])
        with self.assertRaises(ValueError):
            self.studio.prepare()
        with self.assertRaisesRegex(ValueError, "unquantized"):
            self.studio.compare("2+2", "auto")

    def test_packaged_web_assets(self):
        html = (UI / "index.html").read_text()
        for file in ("studio.js", "inspect.js", "finder.js", "evaluation.js", "snapshot.js", "recordings.js", "studio.css"):
            self.assertIn('"' + file + '"', html)
            self.assertTrue((UI / file).is_file())
        self.assertNotIn('src="http', html)
        self.assertNotIn("unsafe-eval", html)


MODEL = os.environ.get("RANKSPOOL_CHECK_MODEL")
RUN = os.environ.get("RANKSPOOL_CHECK_RUN")


@unittest.skipUnless(MODEL and RUN, "optional local CPU model and trained packages")
class LiveDesktopTests(unittest.TestCase):
    def test_compare_install_active_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = Desktop(Path(tmp), Path(MODEL), Path(RUN))
            state = session.state()
            self.assertTrue(state["ready"])
            key = "python-core@0.1.0"
            folder = next(entry["path"] for entry in state["entries"] if entry["key"] == key)
            self.assertFalse(session.handle({"action": "install", "path": folder})["history"])
            self.assertEqual(session.handle({"action": "activate", "key": key})["history"], [key])
            prompt = "Write Python solve(x) for x times 3 plus 5."
            results = [session.handle({"action":"compare", "mode":mode, "prompt":prompt})
                       for mode in (key, "auto", "active")]
            self.assertEqual(results[0], results[1])
            self.assertEqual(results[1], results[2])
            self.assertEqual(results[0]["name"], key)
            self.assertTrue(results[0]["skill"][0].startswith("def solve(x)"))
            self.assertFalse(session.handle({"action":"rollback"})["history"])
            with self.assertRaisesRegex(ValueError, "Activate a package"):
                session.compare(prompt, "active")
            self.assertEqual(results[0], session.handle(
                {"action": "compare", "mode": key, "prompt": prompt}))
            self.assertFalse(session.handle({"action":"remove", "key":key})["history"])
            self.assertEqual(session.store.installed(), [])
