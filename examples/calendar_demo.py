"""Parse fictional calendar requests into JSON. No calendar is accessed or changed.

From the repository root, set MODEL to a local MLX-LM chat model directory.
Only training and scoring require the optional mlx-lm package on Apple silicon.

    python examples/calendar_demo.py prepare data/calendar
    python -m mlx_lm.lora --model "$MODEL" --train --data data/calendar --mask-prompt --num-layers 4 --batch-size 1 --iters 150 --adapter-path adapters/calendar
    python examples/calendar_demo.py score data/calendar --model "$MODEL"
    python examples/calendar_demo.py score data/calendar --model "$MODEL" --few-shot 3
    python examples/calendar_demo.py score data/calendar --model "$MODEL" --adapter adapters/calendar

Use validation for tuning. Reserve the test set for final comparisons. These
scores measure structured extraction on synthetic English requests only.
"""

import argparse
import itertools
import json
import os
import random
from pathlib import Path

SYSTEM = (
    'Return only a JSON object with exactly four keys. "action" is "add", "move" '
    'or "cancel". "event" is the lowercase event name without an article. '
    '"day" is the full weekday in English with an initial capital. '
    '"time" is the requested final time as HH:MM (24-hour), or null for cancel. '
    'A move changes the time on the same day. Ignore events left unchanged.'
)
DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
EVENTS = "call rehearsal meeting workout webinar lesson demo interview review briefing".split()
ACTIONS = ("move", "add", "cancel")
# Each split has its own phrasing, with templates in ACTIONS order.
TEMPLATES = {
    "train": [
        ("Move the {e} on {d} to {t}.", "Add a {d} {e} at {t}.", "Cancel the {d} {e}."),
        ("Reschedule my {d} {e} for {t}.", "Book the {e} for {d} at {t}.",
         "Remove my {e} on {d}."),
        ("Change the {d} {e} to {t}, keep {o} as is.", "Schedule the {e} at {t} on {d}.",
         "Drop the {e} on {d} but keep {o}."),
    ],
    "valid": [
        ("Shift the {e} on {d} to {t}.", "Set up the {d} {e} for {t}.",
         "Delete the {e} scheduled for {d}."),
    ],
    "test": [
        ("Move {d}'s {e} to {t}, leave {o} alone.", "Please fit in a new {e} on {d} at {t}.",
         "Keep {o}'s {e}, but call off the one on {d}."),
        ("Make it {t} instead for the {e} on {d}.", "I need a new slot for the {e} at {t} on {d}.",
         "The {d} {e} is off. Leave {o} alone."),
    ],
}


def prepare(directory):
    """Hold out both phrasing and event/weekday pairs across the three files."""
    rng = random.Random(2026)
    pairs = list(itertools.product(DAYS, EVENTS))
    pairs.remove(("Tuesday", "call"))
    rng.shuffle(pairs)
    pairs.insert(54, ("Tuesday", "call"))
    directory.mkdir(parents=True, exist_ok=True)
    for split, start, end in (("train", 0, 48), ("valid", 48, 54), ("test", 54, 70)):
        rows = []
        for i, (day, event) in enumerate(pairs[start:end]):
            templates = TEMPLATES[split][i % len(TEMPLATES[split])]
            for action, template in zip(ACTIONS, templates, strict=True):
                hour = rng.randrange(8, 19)
                other = rng.choice([d for d in DAYS if d != day])
                if split == "test" and i == 0 and action == "move":
                    hour, other = 16, "Friday"
                time = f"{hour % 12 or 12} {'am' if hour < 12 else 'pm'}"
                request = template.format(e=event, d=day, t=time, o=other)
                answer = dict(action=action, event=event, day=day,
                              time=None if action == "cancel" else f"{hour:02d}:00")
                messages = [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": request},
                    {"role": "assistant", "content": json.dumps(answer)},
                ]
                rows.append(json.dumps({"messages": messages}) + "\n")
        if split == "train":
            # One demonstration per action, each with a different event/day.
            rows[1], rows[4] = rows[4], rows[1]
            rows[2], rows[8] = rows[8], rows[2]
        path = directory / f"{split}.jsonl"
        contents = "".join(rows)
        if not path.exists() or path.read_text(encoding="utf-8") != contents:
            with path.open("x", encoding="utf-8") as output:
                output.write(contents)
        print(f"{path} ({len(rows)} examples)")


def predictor(model, adapter):
    """Use local directories only, greedy decoding, and a short output budget."""
    if not (model / "config.json").is_file():
        raise ValueError("--model must point to a local MLX model containing config.json")
    if adapter and not all((adapter / name).is_file() for name in
                           ("adapters.safetensors", "adapter_config.json")):
        raise ValueError("--adapter must contain adapters.safetensors and adapter_config.json")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    from mlx_lm import generate, load
    from mlx_lm.sample_utils import make_sampler

    weights, tokenizer = load(str(model.resolve()), adapter_path=str(adapter.resolve()) if adapter else None)
    sampler = make_sampler(temp=0.0)

    def predict(messages):
        prompt = tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True, enable_thinking=False
        )
        return generate(weights, tokenizer, prompt=prompt, max_tokens=80, sampler=sampler, verbose=False)

    return predict


def unique_keys(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate keys")
    return dict(pairs)


def invalid_number(token):
    raise ValueError(f"invalid JSON number {token}")


def score(directory, predict, limit=None, few_shot=0):
    def read(split):
        with (directory / f"{split}.jsonl").open(encoding="utf-8") as source:
            return [json.loads(line)["messages"] for line in source]

    examples = []
    if few_shot:
        training = read("train")
        if few_shot > len(training):
            raise ValueError("--few-shot exceeds the number of training examples")
        examples = [turn for row in training[:few_shot] for turn in row[1:]]
    cases = read("test")[:limit]
    if not cases:
        raise ValueError("empty test set")
    matches = dict.fromkeys(("action", "event", "day", "time"), 0)
    errors = dict.fromkeys(("invalid_json", "wrong_keys", "wrong_values"), 0)
    report = {"cases": len(cases), "few_shot": few_shot, "matching_fields": matches, "errors": errors}
    for system, request, answer in cases:
        expected = json.loads(answer["content"])
        raw = predict([system, *examples, request])
        try:
            actual = json.loads(raw, object_pairs_hook=unique_keys, parse_constant=invalid_number)
        except ValueError:
            actual = raw
            errors["invalid_json"] += 1
        else:
            if not isinstance(actual, dict) or actual.keys() != expected.keys():
                errors["wrong_keys"] += 1
            else:
                for key in matches:
                    matches[key] += actual[key] == expected[key]
                errors["wrong_values"] += actual != expected
        case = {"request": request["content"], "expected": expected, "actual": actual}
        report.setdefault("first_case", case)
        if actual != expected:
            report.setdefault("first_error", case)
    report["exact"] = len(cases) - sum(errors.values())
    report["exact_rate"] = report["exact"] / len(cases)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare").add_argument("directory", type=Path)
    evaluate = commands.add_parser("score")
    evaluate.add_argument("directory", type=Path)
    evaluate.add_argument("--model", type=Path, required=True)
    evaluate.add_argument("--adapter", type=Path)
    evaluate.add_argument("--limit", type=int)
    evaluate.add_argument("--few-shot", type=int, default=0)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            prepare(args.directory)
        else:
            if (args.limit is not None and args.limit < 1) or args.few_shot < 0:
                parser.error("--limit must be positive and --few-shot must be nonnegative")
            predict = predictor(args.model, args.adapter)
            print(json.dumps(score(args.directory, predict, args.limit, args.few_shot), indent=2))
    except (OSError, ValueError, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
