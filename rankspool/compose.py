"""Offline composition of two dense MLX LoRAs on the same frozen base."""

import json
import re
import sys
import tempfile
from pathlib import Path

from .package import _CONFIG, _WEIGHTS, _check, _identity, _read, pack, verify


def _settings(package):
    config = _read(package / _CONFIG)
    params = config["lora_parameters"]
    keys = params.get("keys")
    _check(keys and len(set(keys)) == len(keys),
           "Composition requires explicit, unique lora_parameters.keys")
    return config["num_layers"], sorted(keys), params


def _layout(names, keys, layers, model):
    """Limit composition to the same explicit targets in every selected block."""
    blocks = {}
    for name in names:
        if name.endswith(".lora_a"):
            match = re.fullmatch(r"(?:.*\.)?layers\.(\d+)\.(.+)\.lora_a", name)
            _check(match, f"Expected a layer-local LoRA target: {name}")
            blocks.setdefault(int(match[1]), []).append(match[2])
    _check(all(sorted(targets) == keys for targets in blocks.values()),
           "Tensor targets disagree with lora_parameters.keys")
    total = _read(model / "config.json").get("num_hidden_layers")
    count = total if layers == -1 else layers
    _check(len(blocks) == count, "Tensor layer count disagrees with num_layers")
    if type(total) is int:
        _check(sorted(blocks) == list(range(total - count, total)),
               "Adapters must target the last num_layers blocks of the model")


def compose(first: Path, second: Path, model: Path, output: Path, name: str,
            version: str, weights: tuple[float, float] = (1., 1.)) -> dict:
    """Produce the weighted sum of two per-layer updates, without touching the base.

    Concatenation adds the ranks and memory costs. It preserves the linear update
    up to float32 rounding, but the joint model still needs behavioral testing.
    """
    _identity(name, version)
    _check(isinstance(weights, (list, tuple)) and len(weights) == 2 and
           all(type(w) in (float, int) and abs(w) <= sys.float_info.max for w in weights),
           "Supply two finite numeric composition weights")
    _check(not any(output.resolve().is_relative_to(p.resolve()) for p in (first, second, model)),
           "Output must be outside the input packages and base model")
    _check(verify(first, model)["model_id"] == verify(second)["model_id"],
           "Both adapters must use the same base model")
    layers, keys, left = _settings(first)
    other_layers, other_keys, right = _settings(second)
    _check((layers, keys, left["dropout"]) == (other_layers, other_keys, right["dropout"]),
           "Adapters must have the same num_layers, targets and dropout")
    rank = left["rank"] + right["rank"]
    _check(rank <= 4096, "Combined rank exceeds the package limit of 4096")
    try:
        import torch
        from safetensors import SafetensorError
        from safetensors.torch import load_file, save_file
    except ImportError as exc:
        raise ValueError("Composition needs torch and safetensors (RankSpool cpu extra)") from exc

    try:
        x, y = (load_file(str(p / _WEIGHTS), device="cpu") for p in (first, second))
    except SafetensorError as exc:
        raise ValueError(f"Cannot read LoRA weights: {exc}") from exc
    _check(x.keys() == y.keys(), "LoRA tensor names differ")
    _layout(x, keys, layers, model)
    scales = [float(w) * params["scale"] for w, params in zip(weights, (left, right))]
    _check(all(abs(s) <= torch.finfo(torch.float32).max for s in scales),
           "Weighted LoRA scale exceeds float32 range")
    tensors = {}
    for key in x:
        a, b = x[key], y[key]
        _check(all(t.ndim == 2 and t.dtype == torch.float32 for t in (a, b)),
               f"Composition supports only 2D float32 LoRA matrices: {key}")
        # MLX computes scale * (input @ A @ B). Concatenate A's columns
        # and the scaled rows of B to sum deltas without cross terms.
        axis = 1 if key.endswith(".lora_a") else 0
        _check(a.shape[1 - axis] == b.shape[1 - axis], f"Incompatible tensor shape: {key}")
        if axis == 0:
            a, b = a * scales[0], b * scales[1]
        tensors[key] = torch.cat((a, b), dim=axis)
        _check(torch.isfinite(tensors[key]).all().item(), f"Non-finite values in {key}")

    config = {"fine_tune_type": "lora", "num_layers": layers,
              "lora_parameters": {"keys": keys, "rank": rank, "scale": 1.0,
                                  "dropout": left["dropout"]}}
    with tempfile.TemporaryDirectory(prefix="rankspool-") as tmp:
        adapter = Path(tmp)
        (adapter / _CONFIG).write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        save_file(tensors, str(adapter / _WEIGHTS))
        return pack(adapter, model, output, name, version)
