"""Greedy calendar JSON generation on CPU with a local 4-bit Qwen3 and intent LoRA.

The dense float32 model stays in RAM for autoregressive decoding. Use a Mac
with at least 32 GiB available. No training or constrained decoding is used.
"""
import argparse
import json
import platform
import resource
import sys
import time
from importlib.metadata import version
from pathlib import Path

from . import calendar_demo
from .cpu_demo import AutoTokenizer, CONFIG, load_file, torch
from .native_mlx import activated, inspect_inputs
from .quantized_lab import unpack
from rankspool.package import verify
from rankspool.store import Store
from safetensors import safe_open
from transformers.models.qwen3.modeling_qwen3 import Qwen3Config, Qwen3ForCausalLM, Qwen3RotaryEmbedding


def load_dense(config, weights):
    """Materialize affine matrices once. The output head shares the embedding."""
    with torch.device("meta"):
        net = Qwen3ForCausalLM(config)
    state = {}
    for key, param in net.named_parameters():
        name = key.removesuffix(".weight")
        if key == "model.embed_tokens.weight":
            # Avoid temporary 1.5 GiB tensors from unpacking the whole vocabulary.
            value = torch.empty(param.shape, dtype=torch.float32)
            for index in range(0, param.shape[0], 4096):
                rows = slice(index, index + 4096)
                value[rows] = unpack(weights, name, rows)
        elif param.ndim == 2:
            value = unpack(weights, name)
        else:
            value = weights.get_tensor(key).float()
        state[key] = value
    state["lm_head.weight"] = state["model.embed_tokens.weight"]
    net.load_state_dict(state, assign=True)
    net.model.rotary_emb = Qwen3RotaryEmbedding(config)
    net.tie_weights()
    return net.eval().requires_grad_(False)


def prompts(data, few_shot):
    """Build the same chat turns as calendar_demo without exposing test targets."""
    def turns(split):
        for line in (data / f"{split}.jsonl").read_text().splitlines():
            yield json.loads(line)["messages"]

    examples = [turn for row in list(turns("train"))[:few_shot] for turn in row[1:]]
    return [[system, *examples, request] for system, request, _ in turns("test")]


def decode(net, tokenizer, conversations):
    chat = [tokenizer.apply_chat_template(
        turns, tokenize=False, add_generation_prompt=True, enable_thinking=False
    ) for turns in conversations]
    batch = tokenizer(chat, padding=True, add_special_tokens=False, return_tensors="pt")
    output = net.generate(**batch, max_new_tokens=80, do_sample=False, use_cache=True,
                          pad_token_id=tokenizer.pad_token_id)
    generated = output[:, batch["input_ids"].size(1):]
    # Strip only the end marker and subsequent padding. Preserve any other
    # special tokens, whitespace or commentary as part of the raw response.
    answers = []
    for ids in generated.tolist():
        if tokenizer.eos_token_id in ids:
            ids = ids[:ids.index(tokenizer.eos_token_id)]
        answers.append(tokenizer.decode(ids, skip_special_tokens=False))
    return answers


def attach(net, path):
    if json.loads((path / "adapter_config.json").read_text()) != CONFIG:
        raise ValueError("Expected the rank-4 intent package with scale 1")
    factors = load_file(path / "adapters.safetensors")
    prefix = f"model.layers.{len(net.model.layers) - 1}.mlp.down_proj."
    a, b = (factors[prefix + key].float() for key in ("lora_a", "lora_b"))
    if not (torch.isfinite(a).all() and torch.isfinite(b).all()):
        raise ValueError("Non-finite adapter weights")
    return net.model.layers[-1].mlp.down_proj.register_forward_hook(
        lambda _, inputs, output: output + inputs[0] @ a @ b
    )


def provenance(package):
    manifest = verify(package)
    return {"model": "Qwen3 4B MLX 4-bit", "python": platform.python_version(),
            "torch": version("torch"), "transformers": version("transformers"),
            "package_version": manifest["version"],
            "adapter_sha256": manifest["files"]["adapters.safetensors"]}


@torch.inference_mode()
def run(model, package, output):
    start = time.monotonic()
    info = inspect_inputs(model) | inspect_inputs(model, package)
    config = json.loads((model / "config.json").read_text())
    quant = config.pop("quantization")
    config.pop("quantization_config", None)
    if (not config.get("tie_word_embeddings") or config.get("use_sliding_window")
            or quant.get("group_size") != 64 or quant.get("mode", "affine") != "affine"):
        raise ValueError("Expected full attention, tied head and 64-value affine groups")
    if any(output.resolve().is_relative_to(path.resolve()) for path in (model, package)):
        raise ValueError("Use an output path outside the model and package")
    output.mkdir(parents=True, exist_ok=False)
    data = output / "data"
    calendar_demo.prepare(data)
    store = Store(output / "store")
    tokenizer = AutoTokenizer.from_pretrained(model, local_files_only=True, padding_side="left")
    conf = Qwen3Config.from_dict(config)
    conf._attn_implementation = "sdpa"
    if tokenizer.eos_token_id != conf.eos_token_id:
        raise ValueError("Tokenizer and generation stop markers disagree")
    with safe_open(model / "model.safetensors", framework="pt", device="cpu") as weights:
        net = load_dense(conf, weights)
    loaded = time.monotonic() - start
    print(f"Ready after {loaded:.1f}s", flush=True)
    answers, results = {}, {}

    def measure(name, shots=0):
        started = time.monotonic()
        inputs = prompts(data, shots)
        answers[name] = decode(net, tokenizer, inputs)
        seconds = time.monotonic() - started
        cases = iter(zip(inputs, answers[name], strict=True))

        def predict(turns):
            messages, result = next(cases)
            if turns != messages:
                raise ValueError("Prompt mismatch between scoring and generation")
            return result

        score = calendar_demo.score(data, predict, few_shot=shots)
        if len(answers[name]) != 48 or score["cases"] != 48:
            raise ValueError("Expected all 48 calendar cases")
        results[name] = score | {"seconds": round(seconds, 2)}
        (output / f"{name}.json").write_text(json.dumps(answers[name], indent=2) + "\n")
        print(name, score["exact"], "exact", round(seconds, 2), "seconds", flush=True)

    measure("base")
    measure("three_shot", 3)
    with activated(store, package, model) as path:
        info.update(provenance(path))
        with attach(net, path):
            measure("adapter")
    measure("rollback")
    if answers["rollback"] != answers["base"]:
        raise ValueError("Raw generated answers changed after rollback")
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report = info | {
        "runtime": "CPU, float32 from affine 4-bit",
        "task": "unconstrained calendar JSON generation with an intent-only adapter",
        "decoding": {"greedy": True, "max_new_tokens": 80, "enable_thinking": False},
        "results": results, "answers": answers, "rollback_identical": True,
        "load_seconds": round(loaded, 2), "seconds": round(time.monotonic() - start, 2),
        "peak_rss_bytes": peak if sys.platform == "darwin" else peak * 1024,
    }
    (output / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("model", "package", "output"):
        parser.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    run(args.model, args.package, args.output)
