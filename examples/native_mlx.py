"""Verify a local CPU package under MLX or train a separate Qwen3 4B JSON adapter."""
import argparse
import gc
import json
import os
import shutil
import sys
import tempfile
import time
from contextlib import contextmanager, redirect_stdout
from io import StringIO
from importlib.metadata import version
from pathlib import Path

from . import calendar_demo
from rankspool.package import model_id, pack, standard_model_config, verify
from rankspool.store import Store

TARGET = "mlp.down_proj"
TRAIN = {"num_layers": 4, "fine_tune_type": "lora", "batch_size": 1, "seed": 2026,
         "learning_rate": 1e-5, "mask_prompt": True, "max_seq_length": 512,
         "lora_parameters": {"keys": ["self_attn.q_proj", "self_attn.v_proj", TARGET],
                             "rank": 8, "scale": 20.0, "dropout": 0.0}}


def inspect_inputs(model, package=None):
    """Verify local files and intended layer before trying to initialize Metal."""
    model_info = standard_model_config(model)
    if model_info.get("model_type") != "qwen3":
        raise ValueError("Expected a local Qwen3 text snapshot")
    layers = model_info["num_hidden_layers"]
    if not package:
        quant = model_info.get("quantization")
        if (layers != 36 or model_info.get("hidden_size") != 2560
                or not isinstance(quant, dict) or quant.get("bits") != 4):
            raise ValueError("JSON training requires the Qwen3 4B 4-bit snapshot")
        return {"model_id": model_id(model), "layers": layers, "bits": 4}
    manifest = verify(package, model)
    config = json.loads((package / "adapter_config.json").read_text())
    rank = config["lora_parameters"]["rank"]
    prefix = f"model.layers.{layers - 1}.{TARGET}."
    with (package / "adapters.safetensors").open("rb") as f:
        size = int.from_bytes(f.read(8), "little")
        if not 0 < size <= 16_777_216:
            raise ValueError("Invalid adapter tensor header")
        header = json.loads(f.read(size))
    header.pop("__metadata__", None)
    shapes = {name: record["shape"] for name, record in header.items()}
    expected = {prefix + "lora_a": [model_info["intermediate_size"], rank],
                prefix + "lora_b": [rank, model_info["hidden_size"]]}
    if (config["num_layers"] != 1 or config["lora_parameters"].get("keys") != [TARGET]
            or shapes != expected):
        raise ValueError("Expected a pair of final down-projection tensors with matching dimensions")
    return {"model_id": manifest["model_id"], "layers": layers, "package": manifest["name"],
            "shapes": shapes}


def check_prompts(tokenizer, data):
    """Verify Qwen's non-thinking generation prompt and target lengths without running MLX."""
    def encode(messages, generation):
        return tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=generation,
            enable_thinking=False, return_dict=False)

    lengths, targets, counts = [], [], {}
    for split, count in (("train", 144), ("valid", 18), ("test", 48)):
        rows = (data / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()
        if len(rows) != count:
            raise ValueError(f"Expected {count} {split} examples")
        counts[split] = len(rows)
        for index, row in enumerate(rows, 1):
            messages = json.loads(row)["messages"]
            prompt = encode(messages[:-1], True)
            full = encode(messages, False)
            where = f"{split} example {index}"
            if not prompt or full[:len(prompt)] != prompt:
                raise ValueError(f"The generation prompt differs from the full conversation in {where}")
            answer = full[len(prompt):]
            if len(full) > TRAIN["max_seq_length"] or len(answer) > 80:
                raise ValueError(f"Token budget exceeded in {where}")
            decoded = tokenizer.decode(answer, skip_special_tokens=True).strip()
            if decoded != messages[-1]["content"]:
                raise ValueError(f"Tokenizer changed the JSON target in {where}")
            lengths.append(len(full))
            targets.append(len(answer))
    return {"examples": counts, "max_sequence_tokens": max(lengths),
            "max_target_tokens": max(targets)}


def check_calendar(model):
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model, local_files_only=True, trust_remote_code=False)
    with tempfile.TemporaryDirectory() as tmp:
        data = Path(tmp)
        with redirect_stdout(StringIO()):
            calendar_demo.prepare(data)
        return check_prompts(tokenizer, data)


def runtime():
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    try:
        import mlx.core as mx
    except ImportError as exc:
        if "No Metal device" in str(exc):
            raise RuntimeError("No Metal device available. Run MLX.command in a Mac session "
                               "with GPU access. Use --check-inputs for an offline file check.") from exc
        raise
    if not mx.metal.is_available():
        raise RuntimeError("Metal is unavailable. Run from a Mac session with GPU access.")
    mx.set_default_device(mx.gpu)
    if (mx.array([2.]) * 3).item() != 6:
        raise RuntimeError("MLX GPU arithmetic failed")
    from mlx_lm import load  # noqa: F401
    return mx


@contextmanager
def activated(store, package, model):
    key = store.install(package, model)
    store.activate(key, model)
    try:
        active = store.current(model)
        if active is None or active.name != key:
            raise ValueError("Unexpected active package")
        yield active
    finally:
        store.rollback(model)
        if store.current(model) is not None:
            raise ValueError("Experimental store failed to return to base")


def check_loaded(mx, model, active):
    """Reject an ignored or altered adapter, even when the loader succeeds."""
    from mlx.utils import tree_flatten
    from mlx_lm import load

    net, _ = load(str(model.resolve()), adapter_path=str(active.resolve()))
    tensors = mx.load(str(active / "adapters.safetensors"))
    loaded = {name: value for name, value in tree_flatten(net.parameters())
              if name.endswith((".lora_a", ".lora_b"))}
    if not tensors or tensors.keys() != loaded.keys():
        raise ValueError("MLX did not attach the same set of adapter tensors")
    differences = {}
    for name, src in tensors.items():
        dst = loaded[name]
        if src.shape != dst.shape or not mx.all(mx.isfinite(dst)).item():
            raise ValueError(f"Invalid loaded tensor {name}")
        delta = mx.max(mx.abs(src.astype(mx.float32) - dst.astype(mx.float32))).item()
        if delta != 0:
            raise ValueError(f"MLX changed {name} by up to {delta}")
        if src.dtype != dst.dtype:
            differences[name] = [str(src.dtype), str(dst.dtype)]
    # Exercise the loaded projection including shape and dtype conversions.
    if not mx.all(mx.isfinite(net(mx.array([[1, 2]])))).item():
        raise ValueError("Non-finite MLX forward pass")
    return {"matched_tensors": len(tensors), "dtype_changes": differences,
            "max_absolute_difference": 0, "finite_forward": True}


def measure(mx, operation, *args):
    gc.collect()
    mx.clear_cache()
    mx.reset_peak_memory()
    started = time.monotonic()
    result = operation(*args)
    mx.synchronize()
    return dict(result, seconds=round(time.monotonic() - started, 3),
                peak_mlx_bytes=mx.get_peak_memory())


def train(model, data, target, steps):
    """Use the same settings in the disposable smoke run and full training."""
    from mlx_lm import lora

    settings = TRAIN | {"iters": steps, "val_batches": 1 if steps == 2 else 18}
    config = target.with_suffix(".settings.json")
    config.write_text(json.dumps(settings, indent=2) + "\n")
    old = sys.argv
    try:
        sys.argv = ["mlx_lm.lora", "--train", "--config", str(config),
                    "--model", str(model.resolve()), "--data", str(data.resolve()),
                    "--adapter-path", str(target.resolve())]
        lora.main()
    finally:
        sys.argv = old
    if not (target / "adapters.safetensors").is_file():
        raise ValueError("MLX training produced no adapter")
    return {"steps": steps}


def package_training(model, output, expected_id):
    """Keep absolute paths and optimizer logs out of the installed package."""
    raw = output / "training"
    config = json.loads((raw / "adapter_config.json").read_text())
    portable = {key: config[key] for key in ("num_layers", "fine_tune_type", "lora_parameters")}
    if any(value != TRAIN[key] for key, value in portable.items()):
        raise ValueError("Saved adapter differs from the experiment settings")
    package = output / "package"
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        clean = Path(tmp)
        (clean / "adapter_config.json").write_text(json.dumps(portable, indent=2) + "\n")
        shutil.copyfile(raw / "adapters.safetensors", clean / "adapters.safetensors")
        if pack(clean, model, package, "calendar-json", "0.1.0")["model_id"] != expected_id:
            raise ValueError("Model changed during training")
    return package


def evaluate(model, data, adapter, shots):
    predict = calendar_demo.predictor(model, adapter)
    answers = []

    def collect(messages):
        raw = predict(messages)
        answers.append(raw)
        return raw

    score = calendar_demo.score(data, collect, few_shot=shots)
    return score | {"answers": answers}


def compare(mx, store, model, package, output):
    data = output / "data"
    results = {}
    for name, shots in (("base", 0), ("three_shot", 3)):
        print(f"Generating 48 calendar responses · {name}", flush=True)
        results[name] = measure(mx, evaluate, model, data, None, shots)
    with activated(store, package, model) as active:
        print("Checking trained adapter tensors", flush=True)
        results["attachment"] = measure(mx, check_loaded, mx, model, active)
        print("Generating 48 calendar responses · adapter", flush=True)
        results["adapter"] = measure(mx, evaluate, model, data, active, 0)
    restored = store.current(model)
    print("Regenerating 48 responses after rollback", flush=True)
    results["rollback"] = measure(mx, evaluate, model, data, restored, 0)
    answers = {k: v.pop("answers") for k, v in results.items() if "answers" in v}
    (output / "answers.json").write_text(json.dumps(answers, indent=2) + "\n")
    if answers["rollback"] != answers["base"] or any(len(v) != 48 for v in answers.values()):
        raise ValueError("Incomplete run or generated text changed after rollback")
    results["rollback_identical"] = True
    return results


def benchmark(mx, model, output, info):
    store = Store(output / "store")
    data = output / "data"
    calendar_demo.prepare(data)
    smoke = measure(mx, train, model, data, output / "smoke", 2)
    (output / "smoke.json").write_text(json.dumps(smoke, indent=2) + "\n")
    print("Two-step trial", smoke, flush=True)
    if smoke["peak_mlx_bytes"] > 8 * 2**30:
        raise ValueError("Two-step trial exceeded 8 GiB of MLX allocations, stopping before training")
    training = measure(mx, train, model, data, output / "training", 150)
    package = package_training(model, output, info["model_id"])
    return {"trial": smoke, "training": training, "settings": TRAIN,
            "results": compare(mx, store, model, package, output)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--package", type=Path, help="check a final-layer CPU package instead of training")
    checks = parser.add_mutually_exclusive_group()
    checks.add_argument("--check-inputs", action="store_true",
                        help="check local files and tokenization without importing MLX")
    checks.add_argument("--preflight", action="store_true", help="check inputs and Metal only")
    parser.add_argument("--output", type=Path, help="fresh experiment folder, default under runs/")
    args = parser.parse_args()
    try:
        info = inspect_inputs(args.model, args.package)
        if not args.package:
            info["calendar"] = check_calendar(args.model)
        print(json.dumps(info, indent=2), flush=True)
        if args.check_inputs:
            return 0
        mx = runtime()
        info.update(mlx=mx.__version__, mlx_lm=version("mlx-lm"))
        if args.preflight:
            print("Metal ready", info["mlx"], "MLX-LM", info["mlx_lm"])
            return 0
        if args.output:
            output = args.output.resolve()
            if any(output.is_relative_to(p.resolve()) for p in (args.model, args.package) if p):
                raise ValueError("Output must be outside the model and package")
            output.mkdir(parents=True, exist_ok=False)
        else:
            Path("runs").mkdir(exist_ok=True)
            output = Path(tempfile.mkdtemp(prefix="mlx-", dir="runs"))
        print("Experiment folder", output, flush=True)
        if args.package:
            with activated(Store(output / "store"), args.package, args.model) as active:
                info["attachment"] = measure(mx, check_loaded, mx, args.model, active)
            info["rolled_back"] = True
        else:
            info.update(benchmark(mx, args.model, output, info))
        report = json.dumps(info, indent=2, allow_nan=False)
        (output / "report.json").write_text(report + "\n")
        print(report)
        return 0
    except (ValueError, ImportError, RuntimeError, OSError, KeyError) as exc:
        print(f"MLX experiment stopped. {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
