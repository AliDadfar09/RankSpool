"""Choose a math scale using validation only. Never overwrite the trained packages."""

import argparse
import json
import shutil
from pathlib import Path

from rankspool.package import pack
from .measure_skills import load_sources, measure, score, write
from .skills_data import SKILLS, cases
from .skills_runtime import PREFILL, Runtime, weighted


def calibrate(rt, run, output):
    adapters, sources = load_sources(rt, run)
    rows = cases("math", "valid")
    scales = (0, 0.05, 0.1, 0.2, 1)
    variants = {str(w): weighted(adapters, (w, 0, 0)) for w in scales}
    answers = measure(rt, "math", rows, variants)
    scores = {key: score(rows, predictions) for key, predictions in answers.items()}
    # Calibrate the package among positive scales. The resolver separately considers no skill.
    best = max(scales[1:], key=lambda w: scores[str(w)]["correct"])
    print("Math scale", best, {k: v["correct"] for k, v in scores.items()}, flush=True)
    output.mkdir(parents=True, exist_ok=False)
    src = run / "packages"
    dst = output / "packages"
    for skill in SKILLS[1:]:
        shutil.copytree(src / skill, dst / skill)
    raw = output / "math"
    raw.mkdir()
    shutil.copyfile(src / "math/adapters.safetensors", raw / "adapters.safetensors")
    config = json.loads((src / "math/adapter_config.json").read_text())
    config["lora_parameters"]["scale"] *= best
    (raw / "adapter_config.json").write_text(json.dumps(config, indent=2) + "\n")
    pack(raw, rt.path, dst / "math", "math-core", "0.2.0")
    write(output / "calibration.json", {
        "split": "valid", "prefill": PREFILL, "model_id": rt.fingerprint,
        "original": sources["math"], "scores": scores, "scale": best,
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    calibrate(Runtime(args.model), args.run, args.output)
