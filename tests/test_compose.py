import json
import tempfile
import unittest
from pathlib import Path

from rankspool.compose import compose
from rankspool.package import pack, verify

try:
    import torch
    from safetensors.torch import load_file, save_file
except ImportError:
    torch = None


@unittest.skipUnless(torch is not None, "requires torch and safetensors")
class ComposeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.model = self.root / "model"
        self.model.mkdir()
        (self.model / "config.json").write_text('{"num_hidden_layers": 2}')
        (self.model / "tokenizer.json").write_text("{}")
        (self.model / "model.safetensors").write_bytes(b"dummy base weights")
        self.output = self.root / "combined"
        self.first = self.build("a", rank=1, scale=3.)

    def build(self, name, rank=2, scale=0.5, width=4, keys=("mlp.down_proj",),
              dtype=None, layers=1, index=1, batched=False, broken=False):
        directory = self.root / (name + "-source")
        directory.mkdir()
        params = {"rank": rank, "scale": scale, "dropout": 0.}
        if keys is not None:
            params["keys"] = keys
        config = {"fine_tune_type": "lora", "num_layers": layers, "lora_parameters": params}
        (directory / "adapter_config.json").write_text(json.dumps(config))
        prefix = f"model.layers.{index}.mlp.down_proj."
        a = torch.arange(width * rank, dtype=dtype or torch.float32).reshape(width, rank) - 2
        b = torch.arange(rank * 3, dtype=a.dtype).reshape(rank, 3) + 1
        if batched:
            a, b = a.unsqueeze(0), b.unsqueeze(0)
        if broken:
            a[0, 0] = float("nan")
        save_file({prefix + "lora_a": a, prefix + "lora_b": b},
                  str(directory / "adapters.safetensors"))
        path = self.root / name
        pack(directory, self.model, path, name, "1.0.0")
        return path

    def combine(self, second, **kwargs):
        return compose(self.first, second, self.model, self.output, "combined", "1.0.0", **kwargs)

    def test_exact_weighted_delta_and_immutable_sources(self):
        second = self.build("b")
        original = [verify(p) for p in (self.first, second)]
        result = self.combine(second, weights=(0.5, -2.))
        self.assertEqual(result, verify(self.output, self.model))
        self.assertEqual(original, [verify(p) for p in (self.first, second)])
        params = json.loads((self.output / "adapter_config.json").read_text())["lora_parameters"]
        self.assertEqual((params["rank"], params["scale"]), (3, 1.))

        def delta(path):
            state = load_file(str(path / "adapters.safetensors"))
            prefix = "model.layers.1.mlp.down_proj."
            return state[prefix + "lora_a"] @ state[prefix + "lora_b"]

        expected = 0.5 * 3. * delta(self.first) - 2. * 0.5 * delta(second)
        torch.testing.assert_close(delta(self.output), expected, rtol=0, atol=0)
        with self.assertRaises(FileExistsError):
            self.combine(second)
        self.assertEqual(result, verify(self.output))

    def test_rejects_incompatible_layout_or_contents(self):
        cases = [
            ({"keys": None}, "explicit"),
            ({"keys": ["self_attn.q_proj"]}, "targets"),
            ({"layers": 2}, "num_layers"),
            ({"index": 0}, "names"),
            ({"width": 5}, "shape"),
            ({"dtype": torch.float16}, "float32"),
            ({"batched": True}, "2D"),
            ({"broken": True}, "Non-finite"),
        ]
        for n, (options, reason) in enumerate(cases):
            with self.subTest(options=options):
                bad = self.build(f"bad{n}", **options)
                with self.assertRaisesRegex(ValueError, reason):
                    self.combine(bad)
                self.assertFalse(self.output.exists())

    def test_both_adapters_must_match_their_declared_targets(self):
        self.first = self.build("aa", keys=["mlp.up_proj"])
        second = self.build("bb", keys=["mlp.up_proj"])
        with self.assertRaisesRegex(ValueError, "disagree"):
            self.combine(second)

    def test_checks_model_and_package_before_composing(self):
        second = self.build("b")
        (second / "unexpected").touch()
        with self.assertRaisesRegex(ValueError, "Unexpected package files"):
            self.combine(second)
        (self.model / "model.safetensors").write_bytes(b"changed")
        other = self.build("other")
        (self.model / "model.safetensors").write_bytes(b"dummy base weights")
        with self.assertRaisesRegex(ValueError, "same base"):
            self.combine(other)
        self.assertFalse(self.output.exists())

    def test_rejects_invalid_weights_and_nested_output(self):
        second = self.build("b")
        for weights in ((True, 1), (1,), (float("nan"), 1.), (1., float("inf")), (1e60, 0)):
            with self.assertRaises(ValueError):
                self.combine(second, weights=weights)
        self.output = self.first / "nested"
        with self.assertRaisesRegex(ValueError, "outside"):
            self.combine(second)
        self.assertFalse(self.output.exists())
