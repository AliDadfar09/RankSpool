"""Offline preview contracts. MLX inference is mocked."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, call, patch

from examples import calendar_preview as preview
from rankspool.package import pack


class CalendarPreviewTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.model = self.root / "model"
        self.model.mkdir()
        self.config = {"model_type": "qwen3", "num_hidden_layers": 36, "hidden_size": 2560,
                       "quantization": {"bits": 4}}
        (self.model / "config.json").write_text(json.dumps(self.config))
        (self.model / "model.safetensors").write_bytes(b"mock")
        (self.model / "tokenizer.json").write_text("{}")
        self.runtime = self.enterContext(patch.object(preview.native_mlx, "runtime"))
        self.predictor = self.enterContext(patch.object(preview.calendar_demo, "predictor"))
        self.prompt = "Move Tuesday's call to 4 pm, leave Friday alone."

    def package(self, name="calendar-json", **overrides):
        raw = self.root / "raw"
        raw.mkdir(exist_ok=True)
        cfg = {k: preview.native_mlx.TRAIN[k]
               for k in ("num_layers", "fine_tune_type", "lora_parameters")}
        (raw / "adapter_config.json").write_text(json.dumps(cfg | overrides))
        prefix = "model.layers.35.mlp.down_proj.lora_"
        header = json.dumps({
            prefix + "a": {"dtype": "F32", "shape": [1, 8], "data_offsets": [0, 32]},
            prefix + "b": {"dtype": "F32", "shape": [8, 1], "data_offsets": [32, 64]},
        }).encode()
        (raw / "adapters.safetensors").write_bytes(len(header).to_bytes(8, "little") + header + bytes(64))
        package = self.root / f"package-{len(list(self.root.iterdir()))}"
        pack(raw, self.model, package, name, "0.1.0")
        return package

    def invoke(self, prompt, package=None):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "stdin", io.StringIO(prompt)), redirect_stdout(out), redirect_stderr(err):
            status = preview.main(self.model, package)
        return status, out.getvalue(), err.getvalue()

    def test_live_conditions_match_benchmark_and_preserve_raw_text(self):
        package = self.package()
        raw = ["{}\n", "uncertain", "  {\n}"]
        generators = [Mock(return_value=answer) for answer in raw]
        self.predictor.side_effect = generators
        status, output, error = self.invoke(self.prompt, package)
        self.assertEqual((status, error), (0, ""))
        self.assertEqual(len(output.splitlines()), 1)
        self.assertEqual(json.loads(output), dict(zip(("base", "three_shot", "adapter"), raw)))
        self.assertEqual(self.predictor.call_args_list,
                         [call(self.model, None), call(self.model, None), call(self.model, package)])
        data = self.root / "data"
        with redirect_stdout(io.StringIO()):
            preview.calendar_demo.prepare(data)
        for generator, shots in zip(generators, (0, 3, 0)):
            recorded = []
            preview.calendar_demo.score(data, lambda turns: recorded.append(turns) or "{}",
                                        limit=1, few_shot=shots)
            generator.assert_called_once_with(recorded[0])
        self.assertEqual(self.runtime.return_value.clear_cache.call_count, 3)
        self.assertEqual(self.runtime.return_value.synchronize.call_count, 3)

    def test_optional_adapter_and_no_request_files(self):
        prompt = "日" * 400
        self.predictor.return_value.return_value = "raw"
        status, output, error = self.invoke(prompt)
        self.assertEqual((status, error), (0, ""))
        self.assertEqual(json.loads(output), {"base": "raw", "three_shot": "raw", "adapter": None})
        self.assertEqual(self.predictor.call_count, 2)
        self.assertEqual(self.predictor.return_value.call_args.args[0][-1]["content"], prompt)
        self.assertEqual(list(self.root.iterdir()), [self.model])

    def test_bad_requests_fail_before_model_lookup(self):
        with patch.object(preview.native_mlx, "inspect_inputs") as inspect:
            for prompt in ("", " \n ", "a" * 401):
                status, output, error = self.invoke(prompt)
                self.assertEqual((status, output), (1, ""))
                self.assertIn("1–400", error)
            inspect.assert_not_called()

    def test_reject_custom_code_and_incompatible_models_before_initialization(self):
        for change in ({"model_file": "custom.py"}, {"model_type": "llama"},
                       {"num_hidden_layers": 28}, {"quantization": {"bits": 8}}):
            (self.model / "config.json").write_text(json.dumps(self.config | change))
            self.assertEqual(self.invoke(self.prompt)[:2], (1, ""))
        self.runtime.assert_not_called()

    def test_reject_wrong_package_configuration_or_modified_files(self):
        for package in (self.package("calendar-intent-4bit"), self.package(num_layers=1),
                        self.package(extra=True), self.package(lora_parameters={
                            **preview.native_mlx.TRAIN["lora_parameters"], "scale": 4})):
            self.assertEqual(self.invoke(self.prompt, package)[:2], (1, ""))
        bad = self.package()
        (bad / "adapters.safetensors").write_bytes(b"invalid")
        self.assertEqual(self.invoke(self.prompt, bad)[:2], (1, ""))
        other = self.package()
        (self.model / "model.safetensors").write_bytes(b"different")
        self.assertEqual(self.invoke(self.prompt, other)[:2], (1, ""))
        self.runtime.assert_not_called()

    def test_inference_failure_does_not_echo_prompt_or_partial_output(self):
        self.predictor.return_value.side_effect = ["raw", RuntimeError(self.prompt)]
        status, output, error = self.invoke(self.prompt)
        self.assertEqual((status, output), (1, ""))
        self.assertNotIn(self.prompt, error)
        self.assertEqual(self.runtime.return_value.clear_cache.call_count, 2)
