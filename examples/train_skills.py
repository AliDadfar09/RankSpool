"""Train three independent final-layer LoRAs on a pinned local Qwen3."""

import argparse
import json
import time
from pathlib import Path

from .skills_data import SKILLS, cases
from .skills_runtime import Runtime, SEED
from rankspool.package import pack


def train(model, output, count=1008):
    runtime = Runtime(model)
    output.mkdir(parents=True, exist_ok=False)
    results = {"model_id": runtime.fingerprint, "seed": SEED, "tasks": {}}
    for skill in SKILLS:
        start = time.monotonic()
        examples = cases(skill, "train")[:count]
        features = runtime.training_features(skill, examples)
        raw = output / "training" / skill
        metrics = runtime.fit(features, raw)
        del features
        package = output / "packages" / skill
        pack(raw, runtime.path, package, skill+"-core", "0.1.0")
        metrics.update(examples=len(examples), seconds=round(time.monotonic()-start, 1))
        print(skill, metrics, flush=True)
        results["tasks"][skill] = metrics
        (output / "training.json").write_text(json.dumps(results, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--count", default=1008, type=int, help="examples per skill")
    args = parser.parse_args()
    if args.count < 8 or args.count > 1008 or args.count % 8:
        parser.error("use a multiple of 8 from 8 through 1008")
    train(args.model, args.output, args.count)
