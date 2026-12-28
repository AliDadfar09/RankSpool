"""Learn a new math adapter with the same prefill at training and inference."""

import argparse
import json
import shutil
import time
from pathlib import Path

from rankspool.package import pack, verify
from rankspool.math_policy import SCALES, choose
from .math_practice import practice
from .measure_skills import measure, score, write
from .skills_runtime import Runtime, weighted, PREFILL, SEED


def train(rt, run, output):
    old = run / "packages/math"
    previous = rt.load_adapter(old)
    output.mkdir(exist_ok=False, parents=True)
    rows = practice("train")
    start = time.monotonic()
    features = rt.training_features("math", rows, match_inference=True)
    training = rt.fit(features, output / "raw", steps=360)
    del features
    training.update(seconds=round(time.monotonic()-start, 1), examples=len(rows), seed=SEED)
    print("Training", training, flush=True)
    calibrate(rt, old, previous, output, training)


def calibrate(rt, old, previous, output, training):
    pack(output / "raw", rt.path, output / "candidate", "math-core", "0.3.0")
    candidate = rt.load_adapter(output / "candidate")
    choices = SCALES
    variants = {"base": None, "previous": previous}
    variants.update({str(w): weighted([candidate], [w]) for w in choices})
    rows = practice("valid")
    answers = measure(rt, "math", rows, variants)
    scores = {key: score(rows, outputs) for key, outputs in answers.items()}
    best = max(choices, key=lambda w: scores[str(w)]["correct"])
    print("Validation", {k: v["correct"] for k, v in scores.items()}, flush=True)
    tuned = output / "scaled"
    shutil.copytree(output / "raw", tuned)
    config = json.loads((tuned / "adapter_config.json").read_text())
    config["lora_parameters"]["scale"] = best
    write(tuned / "adapter_config.json", config)
    new = output / "math"
    pack(tuned, rt.path, new, "math-core", "0.3.0")
    report = dict(
        model_id=rt.fingerprint, training=training, prefill=PREFILL, scores=scores, scale=best,
        original=verify(old), candidate=verify(new), split="valid")
    print("Math decision", choose(report), flush=True)
    write(output / "validation.json", report)
    print("Selected candidate scale", best, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    train(Runtime(args.model), args.run, args.output)
