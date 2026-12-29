"""Small, offline package fixtures shared by the CLI and registry smoke check."""

import json
import tempfile
from pathlib import Path

from .package import model_id, pack, verify
from .store import Store


def _zero_tensors(names):
    # Each entry is a single zero in a 1 x 1 F32 matrix.
    header = {key: {"dtype": "F32", "shape": [1, 1], "data_offsets": [4*i, 4*i+4]}
              for i, key in enumerate(names)}
    raw = json.dumps(header).encode()
    raw += b" " * (-len(raw) % 8)
    return len(raw).to_bytes(8, "little") + raw + bytes(4 * len(names))


def sample_package(root, name):
    """Create a disposable model fingerprint and a valid rank-one adapter."""
    model, adapter, package = root / "model", root / "adapter", root / "package"
    model.mkdir()
    adapter.mkdir()
    for filename in ("config.json", "tokenizer.json"):
        (model / filename).write_text("{}")
    (model / "model.safetensors").write_bytes(_zero_tensors(["layer.weight"]))
    config = {"num_layers": 1, "lora_parameters": {"rank": 1, "scale": 1, "dropout": 0}}
    (adapter / "adapter_config.json").write_text(json.dumps(config))
    (adapter / "adapters.safetensors").write_bytes(_zero_tensors(["layer.lora_a", "layer.lora_b"]))
    return package, pack(adapter, model, package, name, "1.0.0")


def run_demo():
    """Use the real package lifecycle without opening the user's store."""
    with tempfile.TemporaryDirectory(prefix="rankspool-demo-") as tmp:
        root = Path(tmp)
        store, model = Store(root / "store"), root / "model"
        package, manifest = sample_package(root, "sample")
        original = model_id(model)
        if verify(package, model) != manifest:
            raise ValueError("The sample failed verification")
        key = store.install(package, model)
        store.activate(key, model)
        active = store.current(model)
        if active is None or active.name != key:
            raise ValueError("The sample did not activate")
        store.rollback(model)
        if store.current(model) is not None or model_id(model) != original:
            raise ValueError("The original selection or model was not restored")
    return "\n".join((
        "Offline demo  ·  sample tensors, no inference",
        "Verified      adapter files and model fingerprint",
        f"Installed     {key}",
        f"Activated     base  →  {key}",
        f"Rolled back   {key}  →  base",
        "Passed        original model unchanged",
    ))
