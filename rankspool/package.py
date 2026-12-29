"""Local MLX LoRA packages. Digests detect changes, they do not attest authorship."""

import hashlib
import json
import math
import re
import shutil
from pathlib import Path


_CONFIG = "adapter_config.json"
_WEIGHTS = "adapters.safetensors"
_MANIFEST = "skill.json"
_FILES = {_CONFIG, _WEIGHTS}
_MODULE = re.compile(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*")
_HEX = re.compile(r"[0-9a-f]{64}")
_MODEL_FILES = (
    "config.json", "generation_config.json", "tokenizer*", "special_tokens_map.json",
    "added_tokens.json", "vocab.*", "merges.txt", "*.model", "*.tiktoken",
    "*.jinja", "chat_template*.json", "chat_templates/*.jinja",
    "*.safetensors", "*.safetensors.index.json",
)


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _object(pairs):
    result = dict(pairs)
    _check(len(result) == len(pairs), "Duplicate JSON key")
    return result


def _bad_constant(token):
    raise ValueError(f"Invalid JSON number: {token}")


def _parse(data):
    try:
        obj = json.loads(data.decode("utf-8"), object_pairs_hook=_object,
                         parse_constant=_bad_constant)
    except RecursionError as exc:
        raise ValueError("Excessive JSON nesting") from exc
    _check(isinstance(obj, dict), "Expected a JSON object")
    return obj


def _read(path):
    with path.open("rb") as stream:
        data = stream.read(1_048_577)
    _check(len(data) <= 1_048_576, f"{path.name} is too large")
    return _parse(data)


def standard_model_config(model: Path) -> dict:
    """Read built-in model configuration before handing local paths to MLX-LM."""
    config = _read(model / "config.json")
    path = model / "tokenizer_config.json"
    tokenizer = _read(path) if path.exists() else {}
    _check(all(info.get("model_file") is None and not info.get("auto_map")
               for info in (config, tokenizer)),
           "Use a standard model and tokenizer without custom Python modules")
    return config


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def model_id(model: Path) -> str:
    """Fingerprint local model contents, including symlinked Hugging Face snapshots."""
    _check(model.is_dir(), "Expected a local model directory")
    paths = {p.relative_to(model).as_posix(): p for pat in _MODEL_FILES for p in model.glob(pat)}
    _check("config.json" in paths, "Missing model config.json")
    _check(any(p.endswith(".safetensors") for p in paths), "Missing model weights")
    _check(any(p.startswith(("tokenizer.", "vocab.")) or p.endswith((".model", ".tiktoken"))
               for p in paths), "Missing tokenizer")
    digest = hashlib.sha256()
    for name, path in sorted(paths.items()):
        _check(path.is_file() and path.stat().st_size > 0, f"Invalid model file {name}")
        digest.update(name.encode() + b"\0" + bytes.fromhex(_digest(path)))
    return digest.hexdigest()


def _identity(name, version):
    _check(isinstance(name, str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", name),
           "Use a lowercase skill name with letters, digits, hyphens or underscores")
    _check(isinstance(version, str) and len(version) <= 64 and
           re.fullmatch(r"\d+\.\d+\.\d+(?:-[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*)?", version, re.ASCII),
           "Expected a version such as 1.0.0")


def _rank(config):
    params = config.get("lora_parameters")
    layers = config.get("num_layers")
    _check(config.get("fine_tune_type", "lora") == "lora" and isinstance(params, dict),
           "Expected an MLX LoRA adapter")
    _check(type(layers) is int and (layers == -1 or layers > 0), "Invalid num_layers")
    rank, scale, dropout = (params.get(key) for key in ("rank", "scale", "dropout"))
    _check(type(rank) is int and 1 <= rank <= 4096, "Invalid LoRA rank")
    _check(type(scale) in (int, float) and 0 < scale < 2**128, "Invalid LoRA scale")
    _check(type(dropout) in (int, float) and 0 <= dropout < 1, "Invalid LoRA dropout")
    keys = params.get("keys")
    if keys is not None:
        _check(isinstance(keys, list) and keys and
               all(isinstance(k, str) and _MODULE.fullmatch(k) for k in keys), "Invalid LoRA targets")
    return rank


def _weights(path, rank):
    size = path.stat().st_size
    with path.open("rb") as stream:
        length = int.from_bytes(stream.read(8), "little")
        _check(0 < length <= min(size - 8, 16_777_216), "Invalid safetensors header size")
        data = stream.read(length)
        _check(data.startswith(b"{"), "Expected a safetensors JSON header")
        header = _parse(data)
    metadata = header.pop("__metadata__", {})
    # MLX 0.32 serializes the absent optional metadata map as JSON null.
    _check(metadata is None or (isinstance(metadata, dict) and
                                all(isinstance(v, str) for v in metadata.values())),
           "Invalid safetensors metadata")
    pairs, spans = {}, []
    for name, tensor in header.items():
        module, _, leaf = name.rpartition(".")
        _check(_MODULE.fullmatch(module) and leaf in ("lora_a", "lora_b")
               and isinstance(tensor, dict), "Expected MLX LoRA tensors")
        shape, offsets = tensor.get("shape"), tensor.get("data_offsets")
        dtype = tensor.get("dtype")
        _check(dtype in ("F32", "F16", "BF16"), "Invalid adapter dtype")
        _check(isinstance(shape, list) and len(shape) in (2, 3) and
               all(type(n) is int and 0 < n < 2**32 for n in shape), "Invalid tensor shape")
        _check(isinstance(offsets, list) and len(offsets) == 2 and
               all(type(n) is int for n in offsets), "Invalid tensor offsets")
        _check(offsets[1] - offsets[0] == math.prod(shape) * (4 if dtype == "F32" else 2),
               "Tensor byte count disagrees with shape")
        spans.append(offsets)
        pairs.setdefault(module, {})[leaf] = shape
    _check(pairs, "Empty adapter")
    for pair in pairs.values():
        a, b = pair.get("lora_a"), pair.get("lora_b")
        _check(a and b and a[:-2] == b[:-2] and a[-1] == b[-2] == rank,
               "Missing or incompatible LoRA matrix pair")
    cursor = 0
    for start, stop in sorted(spans):
        _check(start == cursor, "Gap or overlap in tensor data")
        cursor = stop
    _check(8 + length + cursor == size, "Unexpected size of adapter weights")


def _payload(directory):
    for name in _FILES:
        path = directory / name
        _check(not path.is_symlink() and path.is_file(), f"Expected regular file {name}")
    _weights(directory / _WEIGHTS, _rank(_read(directory / _CONFIG)))
    return {name: _digest(directory / name) for name in sorted(_FILES)}


def pack(adapter: Path, model: Path, output: Path, name: str, version: str) -> dict:
    """Copy just the native inference files, leaving the original adapter untouched."""
    _identity(name, version)
    _check(not adapter.is_symlink() and adapter.is_dir(), "Expected an adapter directory")
    files = _payload(adapter)
    manifest = {"schema": 1, "name": name, "version": version,
                "model_id": model_id(model), "files": files}
    output.mkdir(parents=True, exist_ok=False)
    try:
        for filename in files:
            with (adapter / filename).open("rb") as src, (output / filename).open("xb") as dst:
                shutil.copyfileobj(src, dst)
            _check(_digest(output / filename) == files[filename], "Adapter changed during copy")
        with (output / _MANIFEST).open("x", encoding="utf-8") as stream:
            json.dump(manifest, stream, indent=2, sort_keys=True)
            stream.write("\n")
    except BaseException:
        shutil.rmtree(output, ignore_errors=True)
        raise
    return manifest


def verify(package: Path, model: Path | None = None) -> dict:
    """Check structure, native adapter integrity and optionally the exact local base."""
    _check(not package.is_symlink() and package.is_dir(), "Expected a package directory")
    _check({p.name for p in package.iterdir()} == _FILES | {_MANIFEST}, "Unexpected package files")
    path = package / _MANIFEST
    _check(not path.is_symlink() and path.is_file(), "Expected regular skill.json")
    manifest = _read(path)
    _check(set(manifest) == {"schema", "name", "version", "model_id", "files"}
           and type(manifest["schema"]) is int and manifest["schema"] == 1, "Invalid skill manifest")
    _identity(manifest["name"], manifest["version"])
    expected = manifest["model_id"]
    _check(isinstance(expected, str) and _HEX.fullmatch(expected), "Invalid model fingerprint")
    _check(manifest["files"] == _payload(package), "Adapter checksum mismatch")
    if model is not None:
        _check(expected == model_id(model), "Base model fingerprint mismatch")
    return manifest
