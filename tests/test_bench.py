"""Local MLX job supervision without importing an ML framework."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rankspool.bench import Benchmarks


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.engine = Benchmarks(self.root)
        self.launcher = self.root / "MLX.command"
        self.launcher.write_text("#!/bin/sh\nexec sleep 30\n")
        self.launcher.chmod(0o700)

    def test_start_and_stop_only_known_jobs(self):
        self.assertEqual(self.engine.status(), {"available": ["calendar"], "jobs": {}})
        for task in ("attach", "composed", "../../other", ""):
            with self.assertRaises(ValueError):
                self.engine.start(task)
        started = self.engine.start("calendar")
        self.addCleanup(self.engine.child.wait, timeout=2)
        self.addCleanup(self.engine.child.terminate)
        job = started["jobs"]["calendar"]
        self.assertTrue(job["running"] and job["can_stop"])
        second = Benchmarks(self.root)
        self.assertTrue(second.status()["jobs"]["calendar"]["running"])
        self.assertFalse(second.status()["jobs"]["calendar"]["can_stop"])
        with self.assertRaises(ValueError):
            second.start("calendar")
        with self.assertRaises(ValueError):
            second.stop()
        with self.assertRaises(ValueError):
            self.engine.start("calendar")
        self.engine.stop()
        self.engine.child.wait(timeout=2)
        self.assertTrue(second.status()["jobs"]["calendar"]["failed"])

    def test_checked_attachments_and_missing_report(self):
        folder = self.root / "runs/mlx-studio-attach-0"
        target = folder / "experiment/report.json"
        target.parent.mkdir(parents=True)
        (folder / "run.log").write_text("line1\nline2\n")
        def status():
            return self.engine.status()["jobs"]["attach"]
        self.assertEqual(status()["message"], "line2")
        info = {"finite_forward": True, "matched_tensors": 2, "max_absolute_difference": 0}
        for ok in (True, False):
            target.write_text(json.dumps({"rolled_back": ok, "attachment": info}))
            self.assertEqual(bool(status().get("failed")), not ok)

    def test_preview_skips_unfinished_runs_and_never_logs_prompt(self):
        folder = self.root / "runs/mlx-studio-calendar-0"
        output = folder / "experiment"
        output.mkdir(parents=True)
        (folder / "run.log").write_text("run stopped")
        (output / "package").mkdir()
        with patch("subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = '{"base":"a","three_shot":"b","adapter":null}'
            prompt = "Please add an event"
            self.assertIsNone(self.engine.preview(prompt)["adapter"])
            self.assertNotIn("--package", run.call_args.args[0])
            self.assertNotIn(prompt, str(run.call_args.args[0]))
            self.assertEqual(run.call_args.kwargs["input"], prompt)
            for prompt in ("    ", "x"*401):
                with self.assertRaises(ValueError):
                    self.engine.preview(prompt)
            self.assertEqual(run.call_count, 1)

    def test_read_finished_calendar_and_verify_rollback(self):
        folder = self.root / "runs/mlx-studio-calendar-1"
        target = folder / "experiment/report.json"
        target.parent.mkdir(parents=True)
        (folder / "run.log").write_text("done")
        results = {k: {"cases": 48, "exact": n} for k,n in
                   zip(("base", "three_shot", "adapter", "rollback"), (22, 33, 44, 22))}
        results["rollback_identical"] = True
        target.write_text(json.dumps({"results": results}))
        self.assertEqual(self.engine.status()["jobs"]["calendar"]["scores"], [22,33,44,22])
        results["rollback_identical"] = False
        target.write_text(json.dumps({"results": results}))
        self.assertTrue(self.engine.status()["jobs"]["calendar"]["failed"])
