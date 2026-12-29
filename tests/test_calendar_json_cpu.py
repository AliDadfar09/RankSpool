"""Offline checks using a tiny Qwen3 and local synthetic examples."""
import importlib.util
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

DEPS = all(importlib.util.find_spec(k) for k in ("safetensors", "transformers", "torch"))


class CalendarReportTests(unittest.TestCase):
    def test_regrade_recorded_answers_without_model_dependencies(self):
        from examples import calendar_demo
        path = Path(__file__).resolve().parents[1] / "results/calendar_json_cpu.json"
        report = json.loads(path.read_text())
        answers = report["answers"]
        self.assertEqual(set(answers), {"base", "three_shot", "adapter", "rollback"})
        self.assertEqual(answers["base"], answers["rollback"])
        self.assertTrue(report["rollback_identical"])
        with TemporaryDirectory() as temp, redirect_stdout(io.StringIO()):
            data = Path(temp)
            calendar_demo.prepare(data)
            for name, predictions in answers.items():
                with self.subTest(condition=name):
                    self.assertEqual(len(predictions), 48)
                    responses = iter(predictions)
                    score = calendar_demo.score(
                        data, lambda _: next(responses), few_shot=3 if name == "three_shot" else 0
                    )
                    recorded = report["results"][name].copy()
                    self.assertGreater(recorded.pop("seconds"), 0)
                    self.assertEqual(score, recorded)


@unittest.skipUnless(DEPS, "optional CPU dependencies")
class CalendarGenerationTests(unittest.TestCase):
    def test_test_targets_are_absent_from_prompts(self):
        from examples.calendar_json_cpu import prompts, calendar_demo
        with TemporaryDirectory() as temp, redirect_stdout(io.StringIO()):
            data = Path(temp)
            calendar_demo.prepare(data)
            base, three = prompts(data, 0), prompts(data, 3)
            self.assertEqual(len(base), 48)
            self.assertEqual([t["role"] for t in three[0]],
                             ["system"] + ["user", "assistant"] * 3 + ["user"])
            for shots, expected in ((0, base), (3, three)):
                inputs = []
                calendar_demo.score(data, lambda t: inputs.append(t) or "{}", few_shot=shots)
                self.assertEqual(inputs, expected)
            test_data = data / "test.jsonl"
            rows = [json.loads(line) for line in test_data.read_text().splitlines()]
            for row in rows:
                row["messages"][-1]["content"] = "poison"
            test_data.write_text("\n".join(json.dumps(row) for row in rows))
            self.assertEqual(prompts(data, 0), base)
            self.assertEqual(prompts(data, 3), three)

    def test_decode_discards_only_prompt_and_eos_suffix(self):
        from examples.calendar_json_cpu import torch, decode
        model = Mock()
        tok = Mock(eos_token_id=9, pad_token_id=0)
        tok.return_value = {"input_ids": torch.tensor([[1, 2], [1, 3]])}
        tok.decode.side_effect = lambda ids, **kw: str(ids)
        model.generate.return_value = torch.tensor([[1, 2, 4, 9, 0], [1, 3, 5, 6, 0]])
        self.assertEqual(decode(model, tok, [[], []]), ["[4]", "[5, 6, 0]"])
        self.assertFalse(tok.decode.call_args.kwargs["skip_special_tokens"])
        self.assertFalse(model.generate.call_args.kwargs["do_sample"])
        self.assertEqual(model.generate.call_args.kwargs["max_new_tokens"], 80)

    def test_dense_forward_and_scoped_adapter(self):
        from examples.calendar_json_cpu import (
            torch, load_dense, Qwen3Config, Qwen3ForCausalLM, CONFIG, attach,
        )
        from safetensors.torch import save_file
        config = Qwen3Config(vocab_size=64, hidden_size=64, head_dim=16, intermediate_size=128,
                             num_attention_heads=4, num_key_value_heads=2, num_hidden_layers=2,
                             tie_word_embeddings=True)
        config._attn_implementation = "sdpa"
        reference = Qwen3ForCausalLM(config).eval().requires_grad_(False)
        weights = {}
        rng = torch.Generator().manual_seed(4)
        for name, parameter in reference.named_parameters():
            if parameter.ndim == 1:
                weights[name] = parameter
                continue
            key = name.removesuffix(".weight")
            codes = torch.randint(16, parameter.shape, generator=rng)
            parameter.copy_((codes.float() - 8) / 64)
            shape = (parameter.size(0), parameter.size(1) // 64)
            packed = codes.reshape(parameter.size(0), -1, 8) << torch.arange(0, 32, 4)
            weights[name] = packed.sum(-1).to(torch.uint32)
            weights[key + ".scales"] = torch.full(shape, 1 / 64)
            weights[key + ".biases"] = torch.full(shape, -8 / 64)
        net = load_dense(config, Mock(get_tensor=weights.__getitem__))
        ids = torch.tensor([[1, 2, 3]])
        base = reference(ids).logits
        self.assertEqual(net.model.embed_tokens.weight.data_ptr(), net.lm_head.weight.data_ptr())
        torch.testing.assert_close(net(ids).logits, base, atol=0, rtol=0)
        with TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "adapter_config.json").write_text(json.dumps(CONFIG))
            prefix = "model.layers.1.mlp.down_proj."
            factors = {prefix + "lora_a": torch.randn(128, 4, generator=rng) * .1,
                       prefix + "lora_b": torch.randn(4, 64, generator=rng) * .1}
            save_file(factors, path / "adapters.safetensors")
            with attach(net, path):
                self.assertFalse(torch.equal(base, net(ids).logits))
            torch.testing.assert_close(net(ids).logits, base, atol=0, rtol=0)
            (path / "adapter_config.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "rank-4"):
                attach(net, path)


if __name__ == "__main__":
    unittest.main()
