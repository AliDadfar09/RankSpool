"""Try free text offline against the four configurations from an existing lab run."""

import argparse
import json
import sys
from pathlib import Path

from .lab import TASKS, apply, inputs
from .cpu_demo import AutoModelForCausalLM, AutoTokenizer, forward, torch
from rankspool.package import model_id, verify


def play(model_path, directory):
    original = model_id(model_path)
    if json.loads((directory / "report.json").read_text())["model_id"] != original:
        raise ValueError("The lab used a different model")
    packages = {"Original": None, "Calendar only": directory / "calendar-skill",
                "Support only": directory / "support", "Both": directory / "combined"}
    for path in list(packages.values())[1:]:
        if verify(path)["model_id"] != original:
            raise ValueError("Wrong package for this model")
    print("Loading local Qwen3 on CPU…", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True, padding_side="left")
    model = AutoModelForCausalLM.from_pretrained(
        model_path, dtype=torch.float32, use_safetensors=True, local_files_only=True
    ).eval().requires_grad_(False)
    print("\nWrite a fictional request. The model can only pick one of three labels.")
    print("No appointment, payment or delivery is made. Nothing is sent or saved by the demo.")
    print("\n  1   Calendar    e.g. Keep Monday's call, but call off the one on Tuesday.")
    print("  2   Support     e.g. I got a receipt but no shipping notice. Is my camera on its way?")
    while True:
        try:
            choice = input("\nChoose 1 or 2, or Q to quit  ›  ").strip().lower()
            if choice in ("q", "quit", "exit"):
                return
            if choice not in ("1", "2"):
                continue
            task = "calendar" if choice == "1" else "support"
            text = input("Your request  ›  ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not 1 <= len(text) <= 400:
            print("Please enter 1–400 characters.")
            continue
        options = TASKS[task][1]
        print("\nChoices   " + " / ".join(options))
        batch, _, head = inputs(tokenizer, model, task, [(text, options[0])])
        for title, path in packages.items():
            with apply(model.model, path):
                scores = forward(model.model, batch, head)
            if path is None:
                baseline = scores
            print(f"{title:18}{options[int(scores[0].argmax())]}")
        restored = forward(model.model, batch, head)
        torch.testing.assert_close(restored, baseline, rtol=0, atol=0)
        print(f"{'Restored':18}{options[int(restored[0].argmax())]}   (all three scores match the original)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    try:
        play(args.model, args.run)
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(f"Cannot open this experiment: {exc}")
