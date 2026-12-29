import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from rankspool.cli import main


class DemoTests(unittest.TestCase):
    def test_demo_needs_no_model_network_or_store(self):
        with tempfile.TemporaryDirectory() as directory, patch("socket.socket") as socket:
            home = Path(directory) / "untouched"
            expected = None
            for _ in range(2):
                with redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(main(["--home", str(home), "demo"]), 0)
                trace = output.getvalue()
                self.assertIn("base  →  sample@1.0.0", trace)
                self.assertIn("sample@1.0.0  →  base", trace)
                self.assertIn("original model unchanged", trace)
                if expected:
                    self.assertEqual(trace, expected)
                expected = trace
            self.assertFalse(home.exists())
            socket.assert_not_called()

    def test_incomplete_rollback_fails_and_cleans_up(self):
        with patch("rankspool.demo.Store.rollback", autospec=True) as rollback, \
                redirect_stderr(io.StringIO()) as error, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["demo"]), 1)
            self.assertIn("not restored", error.getvalue())
            self.assertEqual(out.getvalue(), "")
            self.assertFalse(rollback.call_args.args[0].home.parent.exists())
