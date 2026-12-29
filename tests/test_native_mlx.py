"""Offline contracts. These checks do not claim an MLX or GPU run."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from examples import native_mlx as native
from rankspool.package import pack, verify
from rankspool.store import Store


class NativeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.output = Path(tmp.name)
        self.model = self.output / "model"
        self.model.mkdir()
        self.config = {"model_type": "qwen3", "num_hidden_layers": 2,
                       "hidden_size": 4, "intermediate_size": 8}
        (self.model / "config.json").write_text(json.dumps(self.config))
        (self.model / "model.safetensors").write_bytes(b"model")
        (self.model / "tokenizer.json").write_bytes(b"{}")
        self.adapter = self.output / "training"
        self.adapter.mkdir()
        config = {"fine_tune_type": "lora", "num_layers": 1,
                  "lora_parameters": {"keys": [native.TARGET], "rank": 8, "scale": 1, "dropout": 0}}
        (self.adapter / "adapter_config.json").write_text(json.dumps(config))
        prefix = "model.layers.1.mlp.down_proj."
        self.shapes = {prefix + "lora_a": [8, 8], prefix + "lora_b": [8, 4]}
        weights = {name: {"dtype": "F32", "shape": shape, "data_offsets": offsets}
                   for (name, shape), offsets in zip(self.shapes.items(), ([0, 256], [256, 384]))}
        header = json.dumps(weights).encode()
        (self.adapter / "adapters.safetensors").write_bytes(
            len(header).to_bytes(8, "little") + header + bytes(384))
        self.package = self.output / "source"
        self.fingerprint = pack(self.adapter, self.model, self.package, "demo", "0.1.0")["model_id"]
        self.store = Store(self.output / "store")

    def test_static_attachment_check_is_model_bound(self):
        self.assertEqual(native.inspect_inputs(self.model, self.package)["shapes"], self.shapes)
        with self.assertRaisesRegex(ValueError, "4B"):
            native.inspect_inputs(self.model)
        (self.model / "config.json").write_text(json.dumps(self.config | {"num_hidden_layers": 4}))
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            native.inspect_inputs(self.model, self.package)
        changed = self.output / "changed"
        pack(self.adapter, self.model, changed, "changed", "0.1.0")
        with self.assertRaisesRegex(ValueError, "dimensions"):
            native.inspect_inputs(self.model, changed)

    def test_input_checks_reject_custom_model_or_tokenizer_code(self):
        for filename, extra in (("config.json", {"model_file": "custom.py"}),
                                ("tokenizer_config.json", {"auto_map": {"AutoTokenizer": "remote"}})):
            with self.subTest(filename=filename):
                path = self.model / filename
                path.write_text(json.dumps(self.config | extra))
                with self.assertRaisesRegex(ValueError, "custom Python"):
                    native.inspect_inputs(self.model)
                path.write_text(json.dumps(self.config))

    def test_calendar_checks_decode_targets_and_reject_misaligned_or_long_prompts(self):
        data = self.output / "examples"
        with redirect_stdout(io.StringIO()):
            native.calendar_demo.prepare(data)

        class Tokenizer:
            prefix = [1]
            padding = []

            def apply_chat_template(self, messages, *, add_generation_prompt, **kwargs):
                if add_generation_prompt:
                    return self.prefix
                return [1, messages[-1]["content"], *self.padding]

            def decode(self, tokens, skip_special_tokens):
                return tokens[0]

        tokenizer = Tokenizer()
        report = native.check_prompts(tokenizer, data)
        self.assertEqual(report["examples"], {"train": 144, "valid": 18, "test": 48})
        self.assertEqual(report["max_target_tokens"], 1)
        with patch.object(tokenizer, "prefix", [2]), self.assertRaisesRegex(ValueError, "differs"):
            native.check_prompts(tokenizer, data)
        with patch.object(tokenizer, "padding", [3] * 80), self.assertRaisesRegex(ValueError, "budget"):
            native.check_prompts(tokenizer, data)
        with patch.object(tokenizer, "decode", return_value="{}"), self.assertRaisesRegex(ValueError, "changed"):
            native.check_prompts(tokenizer, data)

    def test_check_inputs_does_not_initialize_metal_or_create_experiment(self):
        output = self.output / "unused"
        argv = ["native_mlx", "--model", str(self.model), "--package", str(self.package),
                "--output", str(output), "--check-inputs"]
        stdout = io.StringIO()
        with patch.object(sys, "argv", argv), patch.object(native, "runtime") as runtime, \
                redirect_stdout(stdout):
            self.assertEqual(native.main(), 0)
        runtime.assert_not_called()
        self.assertFalse(output.exists())
        self.assertEqual(json.loads(stdout.getvalue())["shapes"], self.shapes)

    def test_measured_output_failures_restore_store(self):
        with self.assertRaisesRegex(RuntimeError, "interrupted"):
            with native.activated(self.store, self.package, self.model) as active:
                self.assertEqual(active.name, "demo@0.1.0")
                raise RuntimeError("interrupted")
        self.assertIsNone(self.store.current(self.model))

    def test_training_paths_excluded(self):
        (self.adapter / "adapter_config.json").write_text(
            json.dumps(native.TRAIN | {"model": "/private/model", "data": "/private/data"}))
        package = native.package_training(self.model, self.output, self.fingerprint)
        verify(package, self.model)
        self.assertNotIn("private", (package / "adapter_config.json").read_text())

    def test_trial_guard_stops_before_full_training(self):
        with patch.object(native, "measure", return_value={"peak_mlx_bytes": 9 * 2**30}) as probe, \
                redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, "8 GiB"):
            native.benchmark(Mock(), self.model, self.output, {"model_id": self.fingerprint})
        self.assertEqual(probe.call_count, 1)
        self.assertEqual(probe.call_args.args[-1], 2)

    def test_trainer_uses_local_dataset_and_disposable_output(self):
        target = self.output / "smoke"
        original_argv = sys.argv
        args = []

        def simulate():
            args.extend(sys.argv)
            target.mkdir()
            (target / "adapters.safetensors").touch()

        lm = Mock()
        lm.lora.main.side_effect = simulate
        with patch.dict(sys.modules, {"mlx_lm": lm}):
            native.train(self.model, self.output / "data", target, 2)
        self.assertIs(sys.argv, original_argv)
        self.assertEqual(args[args.index("--adapter-path") + 1], str(target.resolve()))
        settings = json.loads(Path(args[args.index("--config") + 1]).read_text())
        self.assertFalse((self.output / "smoke.json").exists())
        self.assertEqual(settings["iters"], 2)
        self.assertTrue(settings["mask_prompt"])

    def test_comparison_catches_different_text_even_with_identical_scores(self):
        with redirect_stdout(io.StringIO()):
            native.calendar_demo.prepare(self.output / "data")
        responses = [lambda _: "{}"] * 3 + [lambda _: " {}"]
        mx = Mock()
        mx.get_peak_memory.return_value = 512
        with patch.object(native.calendar_demo, "predictor", side_effect=responses), \
                patch.object(native, "check_loaded", return_value={}), \
                self.assertRaisesRegex(ValueError, "changed after rollback"):
            native.compare(mx, self.store, self.model, self.package, self.output)
        self.assertIsNone(self.store.current(self.model))
        saved = json.loads((self.output / "answers.json").read_text())
        self.assertEqual({k: len(v) for k, v in saved.items()}, {
            "base": 48, "three_shot": 48, "adapter": 48, "rollback": 48})
