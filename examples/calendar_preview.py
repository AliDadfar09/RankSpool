"""Compare a single local calendar request in the same conditions as the MLX benchmark."""
import argparse
import gc
import json
import sys
import tempfile
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from . import calendar_demo, native_mlx
from rankspool.package import verify


def demonstrations():
    """Only the existing synthetic calendar examples touch the temporary directory."""
    with tempfile.TemporaryDirectory() as folder:
        data = Path(folder)
        calendar_demo.prepare(data)
        rows = (data / "train.jsonl").read_text(encoding="utf-8").splitlines()
    return [turn for row in rows[:3] for turn in json.loads(row)["messages"][1:]]


def validate(model, package):
    # The native runner rejects custom model/remote tokenizer code before MLX loads.
    info = native_mlx.inspect_inputs(model)
    if package is None:
        return
    manifest = verify(package, model)
    config = json.loads((package / "adapter_config.json").read_text(encoding="utf-8"))
    expected = {key: native_mlx.TRAIN[key]
                for key in ("fine_tune_type", "num_layers", "lora_parameters")}
    if (manifest["name"] != "calendar-json" or manifest["model_id"] != info["model_id"]
            or json.dumps(config, sort_keys=True) != json.dumps(expected, sort_keys=True)):
        raise ValueError("Select a matching calendar-json package from the native MLX benchmark.")


def generate(mx, model, package, messages):
    try:
        # Do not retain the closure that owns the model across comparisons.
        answer = calendar_demo.predictor(model, package)(messages)
        if not isinstance(answer, str):
            raise ValueError("Expected a text response")
        return answer
    except Exception as exc:
        # Tokenization errors can include the request. Keep user text out of logs.
        raise RuntimeError("Local calendar generation failed. Check the model and available memory.") from exc
    finally:
        mx.synchronize()
        gc.collect()
        mx.clear_cache()


def main(model: Path, package: Path | None = None) -> int:
    try:
        prompt = sys.stdin.read(401)
        if not prompt.strip() or len(prompt) > 400:
            raise ValueError("Enter a calendar request of 1–400 characters.")
        with redirect_stdout(StringIO()):
            validate(model, package)
            shots = demonstrations()
            mx = native_mlx.runtime()
            system = {"role": "system", "content": calendar_demo.SYSTEM}
            user = {"role": "user", "content": prompt}
            result = {
                "base": generate(mx, model, None, [system, user]),
                "three_shot": generate(mx, model, None, [system, *shots, user]),
                "adapter": generate(mx, model, package, [system, user]) if package else None,
            }
        print(json.dumps(result))
        return 0
    except (ValueError, ImportError, RuntimeError, OSError, KeyError, TypeError) as exc:
        print(f"Calendar preview stopped. {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--package", type=Path)
    args = parser.parse_args()
    sys.exit(main(args.model, args.package))
