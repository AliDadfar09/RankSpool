"""Optional CPU integration check. Set RANKSPOOL_CHECK_MODEL and RANKSPOOL_CHECK_RUN."""

import os
import unittest
from pathlib import Path
from unittest.mock import patch


MODEL = os.getenv("RANKSPOOL_CHECK_MODEL")
RUN = os.getenv("RANKSPOOL_CHECK_RUN")


@unittest.skipUnless(MODEL and RUN, "set RANKSPOOL_CHECK_MODEL and RANKSPOOL_CHECK_RUN")
class GenerationTests(unittest.TestCase):
    def test_shared_prefix_matches_independent_greedy_decoding(self):
        from examples.skills_data import cases
        from examples.skills_runtime import Runtime, weighted
        import torch
        from transformers import AutoModelForCausalLM

        runtime = Runtime(MODEL)
        packages = Path(RUN).expanduser() / "packages"
        math, python = (runtime.load_adapter(packages / name) for name in ("math", "python"))
        variants = {"base": None, "math": math, "both": weighted([math, python], [1, 1])}
        prompts = [runtime.answer_prompt(skill, cases(skill, "valid")[index]["prompt"])
                   for skill, index in (("math", 1), ("math", 4), ("python", 1))]
        limit = 8
        # Observe raw choices, so different tokenizations of the same text cannot pass.
        with patch.object(runtime.tok, "batch_decode", wraps=runtime.tok.batch_decode) as decode:
            answers = runtime.generate(prompts, variants, limit)
            actual = dict(zip(variants, (c.args[0] for c in decode.call_args_list), strict=True))
        tokenizer, stops = runtime.tok, runtime.stops
        del runtime

        model = AutoModelForCausalLM.from_pretrained(
            Path(MODEL).expanduser(), local_files_only=True, use_safetensors=True,
            dtype=torch.float32,
        ).eval().requires_grad_(False)
        projection = model.model.layers[-1].mlp.down_proj

        # Apply each delta directly inside the last block. Every step recomputes
        # the full prefix for a single prompt with no cache or reference answer.
        def add_update(module, inputs, output):
            for a, b in adapters:
                output = output + (inputs[0] @ a) @ b
            return output

        with torch.inference_mode():
            for name, adapters in (("base", ()), ("math", (math,)), ("both", (math, python))):
                with projection.register_forward_hook(add_update):
                    for i, prompt in enumerate(prompts):
                        tokens = []
                        for _ in range(limit):
                            ids = torch.tensor([prompt + tokens])
                            logits = model(input_ids=ids, use_cache=False, logits_to_keep=1).logits
                            token = logits[0, -1].argmax().item()
                            if token in stops:
                                break
                            tokens.append(token)
                        with self.subTest(variant=name, prompt=i):
                            self.assertEqual(actual[name][i], tokens)
                            text = tokenizer.decode(tokens, clean_up_tokenization_spaces=False)
                            self.assertEqual(answers[name][i], (text, len(tokens) == limit))
