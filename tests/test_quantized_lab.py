"""Check the CPU fallback against ordinary end-to-end Qwen3 inference."""
import importlib.util
import unittest

DEPENDENCIES = all(importlib.util.find_spec(name) for name in ("transformers", "torch", "safetensors"))


class Weights(dict):
    get_tensor = dict.__getitem__


@unittest.skipUnless(DEPENDENCIES, "optional CPU dependencies")
class QuantizedLabTests(unittest.TestCase):
    def test_affine_nibble_order_and_selected_rows(self):
        from examples.quantized_lab import torch, unpack
        source = Weights({
            "p.weight": torch.tensor([[0x76543210, 0xFEDCBA98] * 8] * 2, dtype=torch.uint32),
            "p.scales": torch.tensor([[1., 1.], [2., -3.]]),
            "p.biases": torch.tensor([[0., 0.], [1., -4.]]),
        })
        row = torch.arange(16, dtype=torch.float32).repeat(4)
        actual = unpack(source, "p", [1])
        torch.testing.assert_close(actual[0], torch.cat((row * 2 + 1, row * -3 - 4)))
        source["p.biases"] = torch.zeros(2, 1)
        with self.assertRaisesRegex(ValueError, "layout"):
            unpack(source, "p")

    def test_streamed_states_match_dense_forward(self):
        from examples.quantized_lab import torch, features, Qwen3Config
        from transformers.models.qwen3.modeling_qwen3 import Qwen3ForCausalLM
        config = Qwen3Config(vocab_size=64, hidden_size=64, head_dim=16, intermediate_size=128,
                             num_attention_heads=4, num_key_value_heads=2, num_hidden_layers=2,
                             tie_word_embeddings=True)
        config._attn_implementation = "sdpa"
        model = Qwen3ForCausalLM(config).eval().requires_grad_(False)
        weights = Weights()
        rng = torch.Generator().manual_seed(7)
        for name, parameter in model.named_parameters():
            if parameter.ndim == 1:
                weights[name] = parameter
                continue
            key = name.removesuffix(".weight")
            codes = torch.randint(16, parameter.shape, generator=rng)
            parameter.copy_((codes.float() - 8) * 0.01)
            shifts = torch.arange(0, 32, 4)
            weights[name] = (codes.view(*codes.shape[:-1], -1, 8) << shifts).sum(-1).to(torch.uint32)
            shape = (parameter.size(0), parameter.size(1) // 64)
            weights[key + ".scales"] = torch.full(shape, 0.01)
            weights[key + ".biases"] = torch.full(shape, -0.08)
        ids = torch.tensor([[0, 0, 1, 2, 3], [1, 2, 3, 4, 5]])
        batch = {"input_ids": ids, "attention_mask": (ids != 0).long()}
        x, h = features(config, weights, [batch])
        a = torch.randn(128, 2, generator=rng) * 0.05
        b = torch.randn(2, 64, generator=rng) * 0.05
        with model.model.layers[-1].mlp.down_proj.register_forward_hook(
                lambda _, args, output: output + args[0] @ a @ b):
            reference = model(**batch, use_cache=False).logits[:, -1]
        streamed = model.lm_head(model.model.norm(h + x @ a @ b))
        torch.testing.assert_close(streamed, reference, rtol=1e-4, atol=2e-5)

    def test_aggregate_applies_screen_before_dropping_rows(self):
        from examples.quantized_lab import aggregate
        case = {"base": "a", "rollback": "a", "expected": "b",
                "calendar": "b", "support": "b", "both": "b"}
        control = case | {"expected": "a"}
        report = aggregate({"calendar": [case], "support": [case], "arithmetic": [control]})
        self.assertEqual(report["screen"]["decision"], "keep separate")
        self.assertEqual(report["tasks"]["calendar"]["scores"]["both"]["fixed"], 1)
        self.assertEqual(report["tasks"]["arithmetic"]["scores"]["both"]["broken"], 1)
        self.assertNotIn("rows", report["tasks"]["arithmetic"])
