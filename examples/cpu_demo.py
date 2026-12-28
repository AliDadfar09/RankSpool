"""CPU-only LoRA smoke test for a local (unquantized, HF-compatible) Qwen3.

    python3.11 examples/cpu_demo.py --model "$MODEL" --train .local-demo/adapter
    python3.11 examples/cpu_demo.py --model "$MODEL" --adapter "$INSTALLED"

Requires torch, transformers and safetensors. Scores only the next token among
move/add/cancel, not calendar JSON generation. Never reads a real calendar.
"""

import argparse
import json
import os
import sys
import time
from contextlib import redirect_stdout
from pathlib import Path

for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
                 "MKL_NUM_THREADS"):
    os.environ[variable] = "4"
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                  TOKENIZERS_PARALLELISM="false", HF_HUB_DISABLE_PROGRESS_BARS="1")

import torch
from safetensors.torch import load_file, save_file
from transformers import AutoModelForCausalLM, AutoTokenizer

if __package__:
    from .calendar_demo import ACTIONS, prepare
else:
    from calendar_demo import ACTIONS, prepare

RANK = 4
CONFIG = {"fine_tune_type": "lora", "num_layers": 1,
          "lora_parameters": {"keys": ["mlp.down_proj"], "rank": RANK, "scale": 1.0, "dropout": 0.0}}


def encode_requests(tokenizer, messages):
    prompts = [tokenizer.apply_chat_template(
        [{"role": "user", "content": message}], tokenize=False,
        add_generation_prompt=True, enable_thinking=False
    ) for message in messages]
    return [tokenizer(prompts[i:i+12], padding=True, add_special_tokens=False, return_tensors="pt")
            for i in range(0, len(prompts), 12)]


def dataset(directory, split, tokenizer, *, examples=False):
    context = []
    if examples:
        for line in (directory / "train.jsonl").read_text(encoding="utf-8").splitlines()[:3]:
            _, query, answer = json.loads(line)["messages"]
            context.append(query["content"] + " -> " + json.loads(answer["content"])["action"])
    prompts, labels = [], []
    for line in (directory / f"{split}.jsonl").read_text(encoding="utf-8").splitlines():
        _, request, answer = json.loads(line)["messages"]
        message = "Classify this calendar request. Answer move, add or cancel.\n"
        if context:
            message += "\n".join(context) + "\n"
        message += request["content"]
        prompts.append(message)
        labels.append(ACTIONS.index(json.loads(answer["content"])["action"]))
    return encode_requests(tokenizer, prompts), torch.tensor(labels)


@torch.no_grad()
def forward(backbone, batches, head):
    # Left padding puts every prediction at the final position.
    return torch.cat([backbone(**batch, use_cache=False).last_hidden_state[:, -1] @ head.T
                      for batch in batches])


def train(backbone, batches, labels, head):
    # Only the final down projection changes. Its input x and the pre-norm
    # residual h are invariant across optimization steps, so cache them once.
    inputs, residuals = [], []
    projection = backbone.layers[-1].mlp.down_proj
    with projection.register_forward_pre_hook(
        lambda _, args: inputs.append(args[0][:, -1].clone())
    ), backbone.norm.register_forward_pre_hook(
        lambda _, args: residuals.append(args[0][:, -1].clone())
    ):
        forward(backbone, batches, head)
    x, h = torch.cat(inputs), torch.cat(residuals)
    a = torch.nn.Parameter(torch.randn(x.size(1), RANK) * 0.01)
    b = torch.nn.Parameter(torch.zeros(RANK, h.size(1)))
    optimizer = torch.optim.Adam([a, b], lr=0.01)
    for _ in range(100):
        logits = backbone.norm(h + x @ a @ b) @ head.T
        loss = torch.nn.functional.cross_entropy(logits, labels)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
    return a.detach(), b.detach()


def main():
    start = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--data", type=Path, default=Path(".local-demo/calendar"))
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--train", type=Path, help="create a fresh adapter directory")
    group.add_argument("--adapter", type=Path, help="evaluate an existing CPU demo adapter")
    args = parser.parse_args()
    if not args.model.is_dir() or (args.train and args.train.exists()):
        parser.error("use a local model directory and a new path for --train")
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    torch.manual_seed(2026)
    with redirect_stdout(sys.stderr):
        prepare(args.data)
    tokenizer = AutoTokenizer.from_pretrained(args.model, local_files_only=True, padding_side="left")
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=torch.float32, use_safetensors=True, local_files_only=True
    ).eval().requires_grad_(False)
    if model.config.model_type != "qwen3":
        parser.error("this demo requires an unquantized Qwen3")
    tokens = [tokenizer.encode(word, add_special_tokens=False) for word in ACTIONS]
    if any(len(ids) != 1 for ids in tokens):
        parser.error("each label must encode to a single token")
    head = model.lm_head.weight[[ids[0] for ids in tokens]]
    backbone = model.model
    prefix = f"model.layers.{len(backbone.layers) - 1}.mlp.down_proj."
    directory = args.train or args.adapter
    weights = directory / "adapters.safetensors"
    config = directory / "adapter_config.json"
    if args.train:
        a, b = train(backbone, *dataset(args.data, "train", tokenizer), head)
        directory.mkdir(parents=True)
        save_file({prefix + "lora_a": a, prefix + "lora_b": b}, weights)
        config.write_text(json.dumps(CONFIG, indent=2) + "\n", encoding="utf-8")
    if json.loads(config.read_text(encoding="utf-8")) != CONFIG:
        parser.error("expected this demo's rank-4 adapter configuration")
    tensors = load_file(weights)
    a, b = (tensors[prefix + key] for key in ("lora_a", "lora_b"))
    test, targets = dataset(args.data, "test", tokenizer)
    base = forward(backbone, test, head)
    prompts, _ = dataset(args.data, "test", tokenizer, examples=True)
    few_shot = forward(backbone, prompts, head)
    with backbone.layers[-1].mlp.down_proj.register_forward_hook(
        lambda _, inputs, output: output + inputs[0] @ a @ b
    ):
        adapted = forward(backbone, test, head)
    rollback = forward(backbone, test, head)
    torch.testing.assert_close(rollback, base, rtol=0, atol=0)
    report = {"task": "three-way calendar intent", "cases": len(targets),
              "parameters": a.numel() + b.numel(), "rollback_logits_identical": True}
    for name, logits in (("base", base), ("three_shot", few_shot),
                         ("adapter", adapted), ("rollback", rollback)):
        predicted = logits.argmax(dim=1)
        report[name] = {"correct": int((predicted == targets).sum()),
                        "correct_by_action": {k: int(((predicted == i) & (targets == i)).sum())
                                              for i, k in enumerate(ACTIONS)}}
    examples = {}
    requests = (args.data / "test.jsonl").read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(requests):
        before, after, restored = [ACTIONS[int(scores[i].argmax())]
                                   for scores in (base, adapted, rollback)]
        truth = ACTIONS[int(targets[i])]
        changed = before != after
        kind = ("corrected" if changed else "already correct") if after == truth else "missed"
        examples.setdefault(kind, dict(request=json.loads(line)["messages"][1]["content"],
                                       expected=truth, base=before, adapter=after, rollback=restored))
    report["examples"] = examples
    report["seconds"] = round(time.monotonic() - start, 2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
