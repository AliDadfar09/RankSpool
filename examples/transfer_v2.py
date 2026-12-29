"""Validation-selected calendar transfer from Qwen3 to Granite Docling's text decoder."""
import argparse
import gc
import json
import random
import resource
import sys
import time
from contextlib import redirect_stdout
from pathlib import Path

from . import calendar_demo, desk_task

SEED = 2026
TEMPERATURE = 2
TEACHER_WEIGHT = .25

# Each event gets all three requests on the same day. Names are disjoint from
# every earlier calendar split. Each phrasing occurs twice with different names.
EVENTS = (
    "pottery workshop", "violin audition", "garden tour", "dental cleaning",
    "book club", "swim practice", "film screening", "studio visit",
    "ballet class", "chess match", "bike fitting", "passport appointment",
    "choir practice", "car inspection", "flute audition", "museum tour",
    "bread workshop", "haircut", "photo shoot", "skating class",
    "flower delivery", "eye exam", "driving test", "apartment viewing",
)
PHRASINGS = (
    ("Move my {e} to {t} on {d}, same place.",
     "Add the {e} to my calendar for {t} on {d}.",
     "Cancel my {e} on {d}, please."),
    ("Reschedule the {d} {e} so it starts at {t}.",
     "Book a new spot for the {d} {e} at {t}.",
     "Remove the {d} {e} from the diary."),
    ("For the {e} on {d}, change the start time to {t}.",
     "For {d}, schedule a new {e} at {t}.",
     "For {d}, drop the {e} altogether."),
    ("Can you push my {d} {e} back to {t}?",
     "Can you put a {e} in my {d} schedule at {t}?",
     "Can you take the {e} off my {d} schedule?"),
    ("Please shift the {e} to {t}, still on {d}.",
     "Please reserve {t} for a new {e} on {d}.",
     "Please call off the {e} we had down for {d}."),
    ("Postpone the {e} until {t} on {d}, please.",
     "Insert an entry for the {e} at {t} on {d}.",
     "Erase the entry for the {e} on {d}."),
    ("The {e} on {d} has a new start time of {t}. Update it.",
     "The {e} on {d} at {t} is missing from my calendar. Put it there.",
     "The {e} on {d} won't happen anymore. Clear that slot."),
    ("Keep the {d} {e}, but make it {t} instead.",
     "Keep {t} free for a new {e} on {d} by putting it in the diary.",
     "Keep everything else on {d}, but scratch the {e}."),
    ("I need the {e} on {d} an hour later, at {t}.",
     "I need a new calendar entry for the {e} on {d} at {t}.",
     "I no longer need the {d} {e}. Clear it out."),
    ("My {d} {e} should now be at {t}. Same booking.",
     "My first {e} is at {t} on {d}. Save that date.",
     "My {d} {e} fell through. Delete it."),
    ("On {d}, the {e} is going ahead at {t} instead of noon.",
     "On {d}, pencil in the {e} for {t}.",
     "On {d}, free up the time set aside for my {e} entirely."),
    ("Edit the existing {e} on {d} to start at {t}.",
     "Create a slot for the {e} at {t} this {d}.",
     "Delete the {d} {e} without finding another time."),
)


def fresh():
    rows = []
    for i, event in enumerate(EVENTS):
        values = dict(e=event, d=calendar_demo.DAYS[i % 7], t=f"{i % 6 + 1} pm")
        row = PHRASINGS[i % len(PHRASINGS)]
        rows.extend((text.format(**values), action)
                    for text, action in zip(row, calendar_demo.ACTIONS, strict=True))
    return rows


def controls():
    """New unrelated requests with balanced classes and answer positions."""
    support = [
        ("Where can I get a VAT breakdown on the easel?",
         "Please trace my delayed scarf.",
         "The cap is too small. Can I trade it in?"),
        ("Two payments went through for one suitcase tag. Can you reverse one?",
         "Is the camping tent due before the weekend?",
         "Can I send the unused notebook back?"),
        ("I never received the bill for the vase.",
         "Deliver the skateboard to my aunt instead.",
         "The frame is cracked. I'd like another one in its place."),
        ("Why did my order for the stool cost more than advertised?",
         "The desk fan is missing from the parcel. Where is it?",
         "The sandals don't fit. Can I get my money back if I post them to you?"),
        ("Please email proof that I paid for the compass.",
         "When should I expect the frying pan?",
         "Where should I take this faulty hair dryer for a replacement?"),
        ("My voucher wasn't counted on the binoculars. Please correct the total.",
         "I need the umbrella stand shipped to my new address.",
         "I got two identical fountain pens as gifts. Can I return one?"),
        ("My debit card was refused for the belt. Why?",
         "The courier skipped our building. Can they retry with my coat?",
         "Do I need to pay postage when sending back my electric razor?"),
        ("I see another debit for the saxophone after I paid in full.",
         "What tracking number was assigned to the mixer?",
         "Can you exchange a sealed printer for another model?"),
    ]
    tickets = [pair for group in support for pair in zip(group, desk_task.ACTIONS, strict=True)]
    arithmetic, rng = [], random.Random(31337)
    for i in range(36):
        left, right = 50 + i, rng.randrange(1, 20)
        numbers = [left + right - 1, left + right + 1]
        rng.shuffle(numbers)
        numbers.insert(i % 3, left + right)
        opts = "   ".join(f"{k}) {v}" for k, v in zip("ABC", numbers, strict=True))
        arithmetic.append((f"What is {left} + {right}?   {opts}", "ABC"[i % 3]))
    return {"support": tickets, "arithmetic": arithmetic}


def soft_targets(logits, truth):
    """Anchor originals to known labels. Blend rewritten labels with Qwen's probabilities."""
    import torch
    gold = torch.nn.functional.one_hot(truth, 3).float()
    if logits.shape != gold.shape or not torch.isfinite(logits).all():
        raise ValueError("Expected three finite teacher scores for each training request")
    blended = (1 - TEACHER_WEIGHT) * gold + TEACHER_WEIGHT * (logits / TEMPERATURE).softmax(dim=1)
    return torch.cat((gold, blended))


def choose_strength(scores):
    # Lowest validation log loss wins. Prefer a smaller update on a tie.
    return min(scores, key=lambda row: (row["loss"], row["strength"]))["strength"]


def teacher_scores(source, package, rows):
    from .lab import AutoModelForCausalLM, AutoTokenizer, apply, forward, inputs, torch
    tok = AutoTokenizer.from_pretrained(source, local_files_only=True, padding_side="left")
    net = AutoModelForCausalLM.from_pretrained(
        source, dtype=torch.float32, local_files_only=True, use_safetensors=True
    ).eval().requires_grad_(False)
    if net.config.model_type != "qwen3":
        raise ValueError("Expected Qwen3")
    batches, _, head = inputs(tok, net, "calendar", rows)
    with apply(net.model, package):
        return forward(net.model, batches, head)


def experiment(source, package, target, output):
    from . import lab
    from .lab import TASKS
    from .transfer import bridge as rewrite, paired, student
    from rankspool.package import model_id, pack, verify
    from rankspool.store import Store

    start = time.monotonic()
    torch = lab.torch
    torch.set_num_threads(3)
    source_info = verify(package, source)
    if source_info["name"] != "calendar-intent":
        raise ValueError("Expected a calendar-intent teacher")
    if any(output.resolve().is_relative_to(p.resolve()) for p in (source, package, target)):
        raise ValueError("Use a separate output directory")
    output.mkdir(parents=True, exist_ok=False)
    data = output / "data"
    with redirect_stdout(sys.stderr):
        calendar_demo.prepare(data)
    original = list(lab.calendar_cases(data, "train"))
    bridge = list(rewrite(original))
    if [y for _, y in original] != [y for _, y in bridge]:
        raise ValueError("Training pairs became misaligned")
    timer = time.monotonic()
    teacher = teacher_scores(source, package, bridge)
    seconds = {"teacher": round(time.monotonic() - timer, 2)}
    gc.collect()
    tok = lab.AutoTokenizer.from_pretrained(target, local_files_only=True, padding_side="left")
    net = student(target)
    if not 0 <= tok.pad_token_id < net.model.embed_tokens.num_embeddings:
        raise ValueError("Invalid student padding token")
    store = Store(output / "store")
    prefix = f"model.layers.{len(net.model.layers)-1}.mlp.down_proj."
    train = lab.inputs(tok, net, "calendar", bridge)
    expanded = lab.inputs(tok, net, "calendar", original + bridge)
    valid, expected, vhead = lab.inputs(tok, net, "calendar", list(lab.calendar_cases(data, "valid")))
    gold = train[1]
    modes = {"direct": (train, gold), "distilled": (train, teacher.argmax(1)),
             "expanded": (expanded, expanded[1]), "hybrid": (expanded, soft_targets(teacher, gold))}
    keys, calibration = {}, {}
    for name, ((batches, _, head), labels) in modes.items():
        timer = time.monotonic()
        torch.manual_seed(SEED)
        a, b = lab.train(net.model, batches, labels, head)
        seconds[name] = round(time.monotonic() - timer, 2)
        raw = output / (name + "-raw")
        raw.mkdir()
        (raw / "adapter_config.json").write_text(json.dumps(lab.CONFIG) + "\n")

        def save(scale):
            lab.save_file({prefix + "lora_a": a, prefix + "lora_b": b * scale},
                          raw / "adapters.safetensors")

        scores = []
        for strength in ((.5, .75, 1.) if name in ("expanded", "hybrid") else (1.,)):
            save(strength)
            with lab.apply(net.model, raw):
                logits = lab.forward(net.model, valid, vhead)
            loss = float(torch.nn.functional.cross_entropy(logits, expected))
            scores.append({"strength": strength, "loss": loss,
                           "correct": int((logits.argmax(1) == expected).sum())})
        selected = choose_strength(scores)
        calibration[name] = {"validation": scores, "strength": selected}
        save(selected)
        pack(raw, target, output / name, "docling-" + name, "0.2.0")
        keys[name] = store.install(output / name, target)
        print(name, "validation", scores, flush=True)
    lock = {"temperature": TEMPERATURE, "teacher_fraction_on_rewrites": TEACHER_WEIGHT, "seed": SEED,
            "settings": calibration, "validation_cases": len(expected),
            "weights": {k: verify(output / k)["files"]["adapters.safetensors"] for k in keys}}
    (output / "frozen.json").write_text(json.dumps(lock, indent=2, allow_nan=False) + "\n")
    # Test inputs are encoded only after the four trained packages have been locked.
    sets = {"fresh": fresh(), "calendar": list(lab.calendar_cases(data, "test")), **controls()}
    print("Locked. Scoring", {k: len(v) for k, v in sets.items()}, flush=True)
    encoded = {k: lab.inputs(tok, net, "calendar" if k == "fresh" else k, v)
               for k, v in sets.items()}
    base, results, predictions = {}, {}, {}
    timer = time.monotonic()
    for mode in ("base", *keys, "rollback"):
        if mode in keys:
            store.activate(keys[mode], target)
        try:
            path = store.current(target)
            if (path.name if path else None) != keys.get(mode):
                raise ValueError("Unexpected active student package")
            if path and verify(path)["files"]["adapters.safetensors"] != lock["weights"][mode]:
                raise ValueError("Adapter changed after validation")
            with lab.apply(net.model, path):
                for task, (batches, truth, head) in encoded.items():
                    logits = lab.forward(net.model, batches, head)
                    if not torch.isfinite(logits).all():
                        raise ValueError("Non-finite student scores")
                    if mode == "base":
                        base[task] = logits
                    if mode == "rollback":
                        torch.testing.assert_close(base[task], logits, rtol=0, atol=0)
                    picked = logits.argmax(1)
                    labels = TASKS["calendar" if task == "fresh" else task][1]
                    predictions.setdefault(task, {})[mode] = [labels[i] for i in picked.tolist()]
                    results.setdefault(task, {"cases": len(truth)})[mode] = paired(
                        base[task].argmax(1), picked, truth)
        finally:
            if mode in keys:
                store.rollback(target)
        print(mode, {k: v[mode]["correct"] for k, v in results.items()}, flush=True)
    seconds["testing"] = round(time.monotonic() - timer, 2)
    seconds["total"] = round(time.monotonic() - start, 2)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (output / "cases.json").write_text(json.dumps(sets, indent=2) + "\n")
    report = {"source": source_info, "target": model_id(target),
              "student": "Granite Docling 258M / Llama text decoder only",
              "rank": 4, "optimizer_steps": 100, "train_pairs": len(original),
              "teacher_correct": int((teacher.argmax(1) == gold).sum()),
              "frozen": lock, "tasks": results, "predictions": predictions,
              "rollback_logits_identical": True, "seconds": seconds,
              "peak_rss_bytes": peak if sys.platform == "darwin" else peak * 1024}
    (output / "results.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "package", "target", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    experiment(**vars(parser.parse_args()))
