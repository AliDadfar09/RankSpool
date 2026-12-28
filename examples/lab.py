"""Train two CPU adapters and compare their installed packages in a fresh store.

From the repository root, run python -m examples.lab --model "$MODEL" --output runs/lab-1
with a local unquantized Qwen3 snapshot. All data is fictional.
"""

import argparse
import json
import sys
from contextlib import nullcontext, redirect_stdout
from pathlib import Path

from .cpu_demo import (
    CONFIG, AutoModelForCausalLM, AutoTokenizer, encode_requests, forward, load_file,
    save_file, torch, train,
)
from . import calendar_demo, desk_task
from .checks import arithmetic, challenge, check_combination, summarize
from rankspool.compose import compose
from rankspool.package import pack
from rankspool.store import Store

CALENDAR = "Classify this calendar request. Answer move, add or cancel."
TASKS = {
    "calendar": (CALENDAR, calendar_demo.ACTIONS),
    "support": (desk_task.INSTRUCTION, desk_task.ACTIONS),
    "arithmetic": ("Answer the math question with A, B or C.", tuple("ABC")),
    "challenge": (CALENDAR, calendar_demo.ACTIONS),
}


def calendar_cases(folder, split):
    for line in (folder / f"{split}.jsonl").read_text().splitlines():
        _, query, reply = json.loads(line)["messages"]
        yield query["content"], json.loads(reply["content"])["action"]


def inputs(tokenizer, model, task, cases):
    instruction, choices = TASKS[task]
    tokens = [tokenizer.encode(label, add_special_tokens=False) for label in choices]
    if not all(len(t) == 1 for t in tokens):
        raise ValueError(f"{task} requires single-token choices")
    head = model.lm_head.weight[[t[0] for t in tokens]]
    prompts = encode_requests(tokenizer, [instruction + "\n" + query for query, _ in cases])
    labels = torch.tensor([choices.index(answer) for _, answer in cases])
    return prompts, labels, head


def apply(backbone, path):
    """Attach our demo's package to precisely the final feed-forward projection."""
    if path is None:
        return nullcontext()
    prefix = f"model.layers.{len(backbone.layers) - 1}.mlp.down_proj."
    config = json.loads((path / "adapter_config.json").read_text())
    parameters = config["lora_parameters"]
    if (parameters["keys"] != ["mlp.down_proj"] or config["num_layers"] != 1
            or parameters["scale"] != 1):
        raise ValueError("Expected a final-layer demo adapter with unit scale")
    tensors = load_file(path / "adapters.safetensors")
    a, b = (tensors[prefix + suffix] for suffix in ("lora_a", "lora_b"))
    return backbone.layers[-1].mlp.down_proj.register_forward_hook(
        lambda _, x, y: y + x[0] @ a @ b
    )


def experiment(model_path, output):
    if not model_path.is_dir():
        raise ValueError("Supply a local unquantized Qwen3 directory")
    output.mkdir(parents=True, exist_ok=False)
    store = Store(output / "store")
    data = output / "calendar"
    with redirect_stdout(sys.stderr):
        calendar_demo.prepare(data)
    tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True, padding_side="left")
    model = AutoModelForCausalLM.from_pretrained(
        model_path, dtype=torch.float32, use_safetensors=True, local_files_only=True
    ).eval().requires_grad_(False)
    if model.config.model_type != "qwen3":
        raise ValueError("Expected Qwen3")
    backbone = model.model
    prefix = f"model.layers.{len(backbone.layers)-1}.mlp.down_proj."
    packages = {}
    for task, cases in (("calendar", list(calendar_cases(data, "train"))),
                        ("support", desk_task.cases("train"))):
        print(f"Training {task} on {len(cases)} examples", flush=True)
        torch.manual_seed(2026)
        a, b = train(backbone, *inputs(tokenizer, model, task, cases))
        raw = output / f"{task}-training"
        raw.mkdir()
        save_file({prefix+"lora_a": a, prefix+"lora_b": b}, raw / "adapters.safetensors")
        (raw / "adapter_config.json").write_text(json.dumps(CONFIG, indent=2) + "\n")
        dest = output / task if task != "calendar" else output / "calendar-skill"
        pack(raw, model_path, dest, task+"-intent", "0.1.0")
        packages[task] = store.install(dest, model_path)

    print("Combining the two rank-4 updates with equal weights", flush=True)
    joint = output / "combined"
    fingerprint = compose(store.packages / packages["calendar"], store.packages / packages["support"],
                          model_path, joint, "combined-intent", "0.1.0")["model_id"]
    packages["both"] = store.install(joint, model_path)
    cases = {"calendar": list(calendar_cases(data, "test")), "support": desk_task.cases("test"),
             "arithmetic": arithmetic(), "challenge": challenge()}
    batches = {name: inputs(tokenizer, model, name, rows) for name, rows in cases.items()}
    results = {}
    for mode in ("base", "calendar", "support", "both", "rollback"):
        print(f"Scoring {mode}", flush=True)
        if mode in packages:
            store.activate(packages[mode], model_path)
        path = store.current(model_path)
        if (path.name if path else None) != packages.get(mode):
            raise RuntimeError("Active selection differs from requested experiment")
        with apply(backbone, path):
            results[mode] = {name: forward(backbone, prompts, head)
                             for name, (prompts, _, head) in batches.items()}
        if path is not None:
            store.rollback(model_path)

    tasks = {}
    for task, examples in cases.items():
        torch.testing.assert_close(results["base"][task], results["rollback"][task], rtol=0, atol=0)
        labels = TASKS[task][1]
        rows = []
        for i, (request, expected) in enumerate(examples):
            row = {"request": request, "expected": expected}
            for mode, scores in results.items():
                row[mode] = labels[int(scores[task][i].argmax())]
            rows.append(row)
        tasks[task] = {"choices": labels, "rows": rows, "scores": summarize(rows)}
    report = {"model_id": fingerprint, "model": "Qwen3", "seed": 2026, "weights": [1, 1],
              "exact_rollback": True, "screen": check_combination(tasks), "tasks": tasks}
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    for name, task in tasks.items():
        print(name, len(task["rows"]), {k: s["correct"] for k, s in task["scores"].items()})
    print(report["screen"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    experiment(args.model, args.output)
