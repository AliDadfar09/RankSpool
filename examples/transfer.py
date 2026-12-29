"""CPU-only hard-label distillation from Qwen3 to Granite Docling's Llama text decoder.

The teacher originally trained on different phrasing. Both students
see the same rewritten requests used to generate the teacher labels. Only the source model reads the source package.
"""
import argparse
import gc
import json
import sys
import time
from contextlib import redirect_stdout
from pathlib import Path

from . import calendar_demo, checks, desk_task
from .lab import (AutoModelForCausalLM, AutoTokenizer, CONFIG, apply, calendar_cases,
                  forward, inputs, save_file, torch, train)
from rankspool.compose import compose
from rankspool.package import model_id, pack, verify
from rankspool.store import Store


def bridge(rows):
    """Rewrite only the train split. No validation or test inputs become pseudo-labels."""
    for query, label in rows:
        if label == "move":
            query = query.replace("Move ", "Please postpone ").replace(
                "Reschedule ", "Can you rebook ").replace("Change ", "Push back ")
        elif label == "add":
            query = query.replace("Add ", "Please insert ").replace(
                "Book ", "Reserve ").replace("Schedule ", "Put in ")
        elif label == "cancel":
            query = query.replace("Cancel ", "Please call off ").replace(
                "Remove ", "Erase ").replace("Drop ", "Take out ")
        else:
            raise ValueError("Unexpected class")
        yield query, label


def student(path):
    from safetensors import safe_open
    from transformers import LlamaConfig, LlamaForCausalLM

    config = json.loads((path / "config.json").read_text())
    text = config["text_config"]
    if (config["model_type"] != "idefics3" or text["model_type"] != "llama"
            or config.get("quantization") or text.get("tie_word_embeddings")):
        raise ValueError("Expected an unquantized Granite Docling Llama text decoder")
    # Load only the complete text decoder and output head, leaving vision weights on disk.
    with torch.device("meta"):
        model = LlamaForCausalLM(LlamaConfig(**text))
    state = {}
    with safe_open(path / "model.safetensors", framework="pt") as f:
        for key in f.keys():
            if key.startswith("language_model."):
                name = key.removeprefix("language_model.")
                state[name if name == "lm_head.weight" else "model." + name] = f.get_tensor(key).float()
    model.load_state_dict(state, strict=True, assign=True)
    # Recreate the non-persistent rotary buffers on CPU.
    model.model.rotary_emb = type(model.model.rotary_emb)(config=model.config)
    return model.eval().requires_grad_(False)


def predict(source, package, rows):
    info = verify(package, source)
    if info["name"] != "calendar-intent":
        raise ValueError("Supply the calendar-intent teacher")
    tok = AutoTokenizer.from_pretrained(source, local_files_only=True, padding_side="left")
    model = AutoModelForCausalLM.from_pretrained(
        source, dtype=torch.float32, local_files_only=True, use_safetensors=True
    ).eval().requires_grad_(False)
    if model.config.model_type != "qwen3":
        raise ValueError("Expected Qwen3 teacher")
    batches, _, head = inputs(tok, model, "calendar", rows)
    with apply(model.model, package):
        return forward(model.model, batches, head).argmax(1)


def paired(base, current, truth):
    old, new = base == truth, current == truth
    return {"correct": int(new.sum()), "fixed": int((new & ~old).sum()),
            "broken": int((old & ~new).sum()), "changed": int((base != current).sum())}


def experiment(source, package, target, output):
    output.mkdir(parents=True, exist_ok=False)
    with redirect_stdout(sys.stderr):
        calendar_demo.prepare(output / "data")
    examples = list(bridge(calendar_cases(output / "data", "train")))
    start = time.monotonic()
    teacher = predict(source, package, examples)
    seconds = {"teacher": round(time.monotonic() - start, 2)}
    gc.collect()
    tok = AutoTokenizer.from_pretrained(target, local_files_only=True, padding_side="left")
    model = student(target)
    store = Store(output / "store")
    prefix = f"model.layers.{len(model.model.layers)-1}.mlp.down_proj."
    keys = {}
    for name in ("direct", "distilled", "support"):
        task = "support" if name == "support" else "calendar"
        rows = desk_task.cases("train") if name == "support" else examples
        torch.manual_seed(2026)
        start = time.monotonic()
        batches, labels, head = inputs(tok, model, task, rows)
        if task == "calendar":
            agreement = int((teacher == labels).sum())
        a, b = train(model.model, batches, teacher if name == "distilled" else labels, head)
        seconds[name] = round(time.monotonic() - start, 2)
        raw = output / (name + "-raw")
        raw.mkdir()
        save_file({prefix+"lora_a": a, prefix+"lora_b": b}, raw / "adapters.safetensors")
        (raw / "adapter_config.json").write_text(json.dumps(CONFIG, indent=2)+"\n")
        pack(raw, target, output / name, "docling-"+name, "0.1.0")
        keys[name] = store.install(output / name, target)
        print(name, seconds[name], flush=True)
    compose(output / "distilled", output / "support", target, output / "joint",
            "docling-joint", "0.1.0")
    keys["joint"] = store.install(output / "joint", target)
    sets = {"calendar": list(calendar_cases(output / "data", "test")),
            "challenge": checks.challenge(), "arithmetic": checks.arithmetic(),
            "support": desk_task.cases("test")}
    batches = {task: inputs(tok, model, task, rows) for task, rows in sets.items()}
    base = {}
    results = {}
    for mode in ("base", *keys, "rollback"):
        if mode in keys:
            store.activate(keys[mode], target)
        path = store.current(target)
        if (path.name if path else None) != keys.get(mode):
            raise RuntimeError("Unexpected active student")
        with apply(model.model, path):
            for task, (batch, truth, head) in batches.items():
                logits = forward(model.model, batch, head)
                if mode == "base":
                    base[task] = logits
                if mode == "rollback":
                    torch.testing.assert_close(logits, base[task], atol=0, rtol=0)
                results.setdefault(task, {"cases": len(truth)})[mode] = paired(
                    base[task].argmax(1), logits.argmax(1), truth)
        if path:
            store.rollback(target)
    return {"source": verify(package, source), "target": model_id(target), "seed": 2026,
            "student": "Granite Docling 258M / Llama text decoder only", "rank": CONFIG["lora_parameters"]["rank"],
            "optimizer_steps": 100, "seed_examples": len(examples), "teacher_correct": agreement,
            "seconds": seconds, "tasks": results, "rollback_logits_identical": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "package", "target", "output"):
        parser.add_argument("--"+arg, type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(3)
    report = experiment(**vars(args))
    (args.output / "results.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report["tasks"], indent=2))
