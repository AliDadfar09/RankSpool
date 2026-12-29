"""Exercises use the CLI entry point and synthetic LoRA tensors in a temporary home."""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from rankspool.cli import main


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = self.root / "store"
        self.model = self.root / "model"
        self.model.mkdir()
        for asset in ("config.json", "model.safetensors", "tokenizer.json"):
            (self.model / asset).write_bytes(b"{}")
        self.adapter = self.root / "native"
        self.adapter.mkdir()
        config = {"num_layers": 1, "fine_tune_type": "lora",
                  "lora_parameters": {"rank": 1, "scale": 1, "dropout": 0}}
        (self.adapter / "adapter_config.json").write_text(json.dumps(config))
        header = {
            "model.layers.0.mlp.down_proj.lora_" + k:
                {"dtype": "F32", "shape": [1, 1], "data_offsets": [i*4, i*4+4]}
            for i, k in enumerate(("a", "b"))
        }
        raw = json.dumps(header).encode()
        raw += b" " * (-len(raw) % 8)
        (self.adapter / "adapters.safetensors").write_bytes(len(raw).to_bytes(8, "little") + raw + bytes(8))
        self.base = ("--model", self.model)
        self.key = self.release("0.1.0")

    def cli(self, *argv, fail=False):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stderr(err), redirect_stdout(out):
            code = main(["--home", str(self.store), *map(str, argv)])
        self.assertEqual(code, int(fail), err.getvalue())
        return (err if fail else out).getvalue().strip()

    def release(self, version):
        pkg = self.root / version
        key = self.cli("pack", self.adapter, "--output", pkg, "--name", "calendar",
                       "--version", version, *self.base)
        self.assertEqual(self.cli("install", pkg, *self.base), "Installed " + key)
        return key

    def test_independent_activation_and_rollback(self):
        self.assertEqual(self.cli("current", *self.base), "base")
        self.cli("activate", self.key, *self.base)
        v2 = self.release("0.2.0")
        self.cli("activate", v2, *self.base)
        self.cli("activate", v2, *self.base)
        self.assertIn("* " + v2, self.cli("list"))
        self.assertEqual(self.cli("rollback", *self.base), "Restored " + self.key)
        self.assertEqual(Path(self.cli("current", *self.base)).name, self.key)
        self.cli("remove", self.key, fail=True)
        self.cli("remove", v2)
        self.assertNotIn(v2, self.cli("list"))
        self.cli("rollback", *self.base)
        self.cli("rollback", *self.base, fail=True)
        self.cli("remove", self.key)
        self.assertEqual(self.cli("list"), "No packages installed")
        self.assertTrue((self.root / "0.1.0" / "skill.json").exists())

    def test_list_json_tracks_activation_and_rollback(self):
        earlier = self.release("0.0.1")
        self.cli("activate", self.key, *self.base)
        self.cli("activate", earlier, *self.base)
        self.assertEqual(json.loads(self.cli("list", "--json")), [
            {"key": earlier, "active": True},
            {"key": self.key, "active": False},
        ])
        self.assertEqual(self.cli("list"), f"* {earlier}\n  {self.key}")

        self.cli("rollback", *self.base)
        self.assertEqual(json.loads(self.cli("list", "--json")), [
            {"key": earlier, "active": False},
            {"key": self.key, "active": True},
        ])

    def test_list_json_empty_store(self):
        self.cli("remove", self.key)
        self.assertEqual(self.cli("list", "--json"), "[]")
        self.assertEqual(self.cli("list"), "No packages installed")

    def test_bad_model_and_unknown_id_leave_state_intact(self):
        self.cli("activate", self.key, *self.base)
        self.cli("activate", "../calendar", *self.base, fail=True)
        token = self.model / "tokenizer.json"
        token.write_text("changed")
        self.cli("install", self.root / "0.1.0", *self.base, fail=True)
        self.cli("activate", self.key, *self.base, fail=True)
        self.assertEqual(self.cli("current", *self.base), "base")
        token.write_text("{}")
        self.assertEqual(Path(self.cli("current", *self.base)).name, self.key)

    def test_changed_adapter_blocks_use_but_can_rollback(self):
        self.cli("activate", self.key, *self.base)
        active = Path(self.cli("current", *self.base))
        (active / "adapters.safetensors").write_bytes(b"damaged")
        self.cli("current", *self.base, fail=True)
        with patch("rankspool.cli.run") as run:
            self.cli("run", "test", *self.base, fail=True)
            run.assert_not_called()
        self.cli("rollback", *self.base)
        self.assertEqual(self.cli("current", *self.base), "base")

    def test_version_collision_and_reinstallation(self):
        self.cli("install", self.root / "0.1.0", *self.base)
        config = self.adapter / "adapter_config.json"
        config.write_text(config.read_text() + "\n")
        candidate = self.root / "other"
        self.cli("pack", self.adapter, "--output", candidate, "--name", "calendar",
                 "--version", "0.1.0", *self.base)
        self.cli("install", candidate, *self.base, fail=True)
        self.cli("activate", self.key, *self.base)
        self.assertEqual(Path(self.cli("current", *self.base)).name, self.key)

    def test_rollback_skips_removed_versions_and_fails_closed_on_bad_prior(self):
        self.cli("activate", self.key, *self.base)
        prior = Path(self.cli("current", *self.base))
        v2 = self.release("0.2.0")
        self.cli("activate", v2, *self.base)
        (prior / "skill.json").unlink()
        self.cli("rollback", *self.base, fail=True)
        self.assertEqual(Path(self.cli("current", *self.base)).name, v2)
        self.cli("remove", self.key)
        self.assertEqual(self.cli("rollback", *self.base), "Restored base")

    def test_runtime_receives_active_package_then_none(self):
        mlx, sampling = Mock(), Mock()
        mlx.load.return_value = (object(), Mock())
        mlx.generate.return_value = "ok"
        with patch.dict(sys.modules, {"mlx_lm": mlx, "mlx_lm.sample_utils": sampling}), \
                patch.dict("os.environ"):
            self.cli("activate", self.key, *self.base)
            active = self.cli("current", *self.base)
            self.assertEqual(self.cli("run", "test", *self.base), "ok")
            mlx.load.assert_called_once_with(str(self.model.resolve()), adapter_path=active)
            self.cli("rollback", *self.base)
            self.cli("run", "test", *self.base)
            mlx.load.assert_called_with(str(self.model.resolve()), adapter_path=None)
