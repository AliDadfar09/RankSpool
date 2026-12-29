"""Two final-layer LoRAs on a frozen affine 4-bit Qwen3 snapshot, using CPU.

This fallback streams one decoder block at a time in float32. It evaluates
three-choice intent classification, separate from native MLX JSON generation.
"""

import argparse
import json
import resource
import sys
import time
from pathlib import Path

from . import calendar_demo, desk_task
from .checks import arithmetic, challenge, check_combination, summarize
from .cpu_demo import CONFIG, RANK, AutoTokenizer, encode_requests, load_file, save_file, torch
from .lab import TASKS, calendar_cases
from rankspool.compose import compose
from rankspool.package import model_id, pack
from rankspool.store import Store
from safetensors import safe_open
from transformers.models.qwen3.modeling_qwen3 import (
    Qwen3Config, Qwen3DecoderLayer, Qwen3RMSNorm, Qwen3RotaryEmbedding,
)


def unpack(weights, name, rows=None):
    """MLX affine 4-bit, 64 weights per scale and bias, low nibble first."""
    packed = weights.get_tensor(name + ".weight")
    scales = weights.get_tensor(name + ".scales")
    biases = weights.get_tensor(name + ".biases")
    if (packed.dtype != torch.uint32 or packed.ndim != 2 or biases.shape != scales.shape
            or packed.shape != (scales.size(0), scales.size(1) * 8)):
        raise ValueError(f"Unsupported affine matrix layout for {name}")
    packed = packed.view(torch.int32)
    if rows is not None:
        packed, scales, biases = packed[rows], scales[rows], biases[rows]
    codes = (packed.unsqueeze(-1) >> torch.arange(0, 32, 4, dtype=torch.int32)) & 15
    blocks = codes.view(*scales.shape, 64).float()
    return blocks.mul_(scales.float().unsqueeze(-1)).add_(biases.float().unsqueeze(-1)).flatten(1)


@torch.no_grad()
def features(config, weights, batches):
    """Cache exactly the two activations independent of the final LoRA."""
    rotary = Qwen3RotaryEmbedding(config)
    states = []
    for batch in batches:
        ids, mask = batch["input_ids"], batch["attention_mask"]
        unique, inverse = torch.unique(ids, return_inverse=True)
        h = unpack(weights, "model.embed_tokens", unique)[inverse]
        causal = torch.ones(ids.size(1), ids.size(1), dtype=torch.bool).tril()
        attention = causal & mask[:, None, None, :].bool()
        positions = (mask.cumsum(1) - 1).clamp_min(0)
        states.append((h, attention, rotary(h, positions)))

    x, residuals = [], []
    for index in range(config.num_hidden_layers):
        print(f"Encoding block {index + 1}/{config.num_hidden_layers}", flush=True)
        with torch.device("meta"):
            layer = Qwen3DecoderLayer(config, index)
        prefix = f"model.layers.{index}."
        params = {}
        for key, item in layer.state_dict().items():
            name = prefix + key
            params[key] = (unpack(weights, name.removesuffix(".weight")) if item.ndim == 2
                           else weights.get_tensor(name).float())
        layer.load_state_dict(params, assign=True)
        layer.eval().requires_grad_(False)
        if index == config.num_hidden_layers - 1:
            layer.mlp.down_proj.register_forward_pre_hook(
                lambda _, args: x.append(args[0][:, -1].clone()))
        for i, (h, attention, positions) in enumerate(states):
            h = layer(h, attention_mask=attention, position_embeddings=positions)
            states[i] = h, attention, positions
            if index == config.num_hidden_layers - 1:
                residuals.append(h[:, -1].clone())
        del layer, params
    return torch.cat(x), torch.cat(residuals)


def fit(norm, x, h, head, labels):
    """Use only the training rows, with the same settings as the CPU demo."""
    torch.manual_seed(2026)
    a = torch.nn.Parameter(torch.randn(x.size(1), RANK) * 0.01)
    b = torch.nn.Parameter(torch.zeros(RANK, h.size(1)))
    optimizer = torch.optim.Adam([a, b], lr=0.01)
    for _ in range(100):
        loss = torch.nn.functional.cross_entropy(norm(h + x @ a @ b) @ head.T, labels)
        if not torch.isfinite(loss):
            raise ValueError("Non-finite training loss")
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
    return a.detach(), b.detach()


def aggregate(records):
    """Apply the existing two-skill screen before dropping individual answers."""
    tasks = {name: {"scores": summarize(rows), "rows": rows, "cases": len(rows)}
             for name, rows in records.items()}
    screen = check_combination(tasks)
    for task in tasks.values():
        del task["rows"]
    return {"tasks": tasks, "screen": screen}


def run(model, output):
    start = time.monotonic()
    source = json.loads((model / "config.json").read_text())
    quant = source.get("quantization", {})
    if (source.get("model_type") != "qwen3" or not source.get("tie_word_embeddings")
            or source.get("num_hidden_layers") != 36 or source.get("hidden_size") != 2560
            or source.get("intermediate_size") != 9728
            or source.get("use_sliding_window") or quant.get("bits") != 4
            or quant.get("group_size") != 64 or quant.get("mode", "affine") != "affine"):
        raise ValueError("Use a tied, full-attention Qwen3 4B MLX affine 4-bit, group size 64")
    if output.resolve().is_relative_to(model.resolve()):
        raise ValueError("Choose an output folder outside the model")
    fingerprint = model_id(model)
    config = Qwen3Config.from_dict(source)
    config._attn_implementation = "sdpa"
    tok = AutoTokenizer.from_pretrained(model, local_files_only=True, padding_side="left")
    output.mkdir(parents=True, exist_ok=False)
    data = output / "data"
    calendar_demo.prepare(data)
    train = {"calendar": list(calendar_cases(data, "train")), "support": desk_task.cases("train")}
    tests = {"calendar": list(calendar_cases(data, "test")), "support": desk_task.cases("test"),
             "arithmetic": arithmetic(), "challenge": challenge()}
    batches, spans, heads = [], {}, {}
    offset = 0
    with safe_open(model / "model.safetensors", framework="pt", device="cpu") as weights:
        for split, tasks in (("train", train), ("test", tests)):
            for task, rows in tasks.items():
                instruction, choices = TASKS[task]
                tokens = [tok.encode(label, add_special_tokens=False) for label in choices]
                if not all(len(t) == 1 for t in tokens):
                    raise ValueError("Labels must be single tokens")
                heads[task] = unpack(weights, "model.embed_tokens", [t[0] for t in tokens])
                batches.extend(encode_requests(tok, [instruction + "\n" + q for q, _ in rows]))
                spans[split, task] = slice(offset, offset + len(rows))
                offset += len(rows)
        norm = Qwen3RMSNorm(config.hidden_size, eps=config.rms_norm_eps).requires_grad_(False)
        norm.weight.copy_(weights.get_tensor("model.norm.weight"))
        x, h = features(config, weights, batches)
    if not torch.isfinite(h).all() or not torch.isfinite(x).all():
        raise ValueError("Non-finite model activations")
    encoded = time.monotonic() - start
    prefix = f"model.layers.{config.num_hidden_layers - 1}.mlp.down_proj."
    store = Store(output / "store")
    packages = {}
    for task, rows in train.items():
        labels = torch.tensor([TASKS[task][1].index(label) for _, label in rows])
        selection = spans["train", task]
        a, b = fit(norm, x[selection], h[selection], heads[task], labels)
        raw = output / (task + "-training")
        raw.mkdir()
        save_file({prefix + "lora_a": a, prefix + "lora_b": b}, raw / "adapters.safetensors")
        (raw / "adapter_config.json").write_text(json.dumps(CONFIG, indent=2) + "\n")
        if pack(raw, model, output / task, task + "-intent-4bit", "0.1.0")["model_id"] != fingerprint:
            raise ValueError("Model changed during training")
        packages[task] = store.install(output / task, model)
    compose(output / "calendar", output / "support", model, output / "both",
            "combined-intent-4bit", "0.1.0")
    packages["both"] = store.install(output / "both", model)
    results = {}
    for mode in ("base", "calendar", "support", "both", "rollback"):
        if mode in packages:
            store.activate(packages[mode], model)
        try:
            active = store.current(model)
            if (active.name if active else None) != packages.get(mode):
                raise ValueError("Unexpected package selection")
            states = h
            if active:
                factors = load_file(active / "adapters.safetensors")
                states = h + x @ factors[prefix + "lora_a"] @ factors[prefix + "lora_b"]
            results[mode] = {task: norm(states[spans["test", task]]) @ heads[task].T
                             for task in tests}
        finally:
            if mode in packages:
                store.rollback(model)
    records = {}
    for task, rows in tests.items():
        torch.testing.assert_close(results["base"][task], results["rollback"][task], rtol=0, atol=0)
        predictions = []
        for i, (question, expected) in enumerate(rows):
            choices = {k: TASKS[task][1][int(v[task][i].argmax())] for k, v in results.items()}
            predictions.append(dict(request=question, expected=expected, **choices))
        records[task] = predictions
        (output / f"{task}.json").write_text(json.dumps(predictions, indent=2) + "\n")
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report = {"model_id": fingerprint, "hidden_size": config.hidden_size,
              "layers": config.num_hidden_layers, "runtime": "CPU, float32 from affine 4-bit",
              "seed": 2026, "steps_per_task": 100, "rank_per_task": RANK, "weights": [1, 1],
              "train": {k: len(v) for k, v in train.items()}, "cached_rollback_logits_identical": True,
              **aggregate(records),
              "encoding_seconds": round(encoded, 2), "seconds": round(time.monotonic() - start, 2),
              "peak_rss_bytes": peak if sys.platform == "darwin" else peak * 1024}
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    for task, summary in report["tasks"].items():
        print(task, {mode: counts["correct"] for mode, counts in summary["scores"].items()})
    print(report["screen"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    run(args.model, args.output)
