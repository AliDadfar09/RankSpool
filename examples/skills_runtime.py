"""Local, full-vocabulary generation for final-layer Qwen3 adapters on CPU."""

import json
import os
from contextlib import contextmanager
from pathlib import Path

for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[key] = os.getenv("RANKSPOOL_THREADS", "4")
os.environ.update(HF_HUB_OFFLINE="1", TOKENIZERS_PARALLELISM="false", HF_HUB_DISABLE_PROGRESS_BARS="1")

import torch
from safetensors.torch import load_file, save_file
from transformers import AutoModelForCausalLM, AutoTokenizer

from rankspool.package import model_id

RANK = 16
SEED = 2026
PREFILL = {"math": "Result: "}
INSTRUCTIONS = {
    "math": "Give only the final integer. No explanation.",
    "python": "Output only the complete Python function def solve(x) on one line. No markdown.",
    "json": 'Return only a compact JSON object with keys "item" and "qty".',
    "control": "Answer with just one word.",
    "unknown": "Answer briefly. For a single fact, give just the answer.",
}


class Runtime:
    def __init__(self, model_path):
        torch.set_num_threads(int(os.getenv("RANKSPOOL_THREADS", "4")))
        self.path = Path(model_path).expanduser().resolve()
        self.fingerprint = model_id(self.path)
        config = json.loads((self.path / "config.json").read_text())
        if (config.get("model_type") != "qwen3" or config.get("quantization")
                or config.get("quantization_config")):
            raise ValueError("Use an unquantized local Qwen3 chat model")
        self.tok = AutoTokenizer.from_pretrained(self.path, local_files_only=True, padding_side="left")
        model = AutoModelForCausalLM.from_pretrained(
            self.path, dtype=torch.float32, local_files_only=True, use_safetensors=True
        ).eval().requires_grad_(False)
        self.net = model.model
        self.head = model.lm_head.weight
        self.proj = self.net.layers[-1].mlp.down_proj
        self.key = f"model.layers.{len(self.net.layers)-1}.mlp.down_proj."
        self.eos = self.tok.eos_token_id
        self.pad = self.tok.pad_token_id
        self.stops = set(model.generation_config.eos_token_id if isinstance(
            model.generation_config.eos_token_id, list) else [self.eos])
        self.stops.add(self.eos)

    def prompt(self, skill, text):
        chat = self.tok.apply_chat_template(
            [{"role": "user", "content": INSTRUCTIONS[skill] + "\n" + text}],
            tokenize=False, add_generation_prompt=True, enable_thinking=False,
        )
        return self.tok.encode(chat, add_special_tokens=False)

    def answer_prompt(self, skill, text):
        """Same short output cue for every configuration, including the unadapted model."""
        tokens = self.prompt(skill, text)
        if skill in PREFILL:
            tokens += self.tok.encode(PREFILL[skill], add_special_tokens=False)
        return tokens

    def padded(self, sequences):
        n = max(map(len, sequences))
        offset = torch.tensor([n - len(row) for row in sequences])
        ids = torch.tensor([[self.pad] * (n-len(row)) + row for row in sequences])
        mask = (torch.arange(n)[None, :] >= offset[:, None]).long()
        positions = (mask.cumsum(1)-1).clamp_min(0)
        return ids, mask, positions

    @contextmanager
    def capture(self, selection):
        # The projection input and the residual immediately before the final RMS
        # normalization are independent of an update to this last projection.
        data = {}
        def save(key):
            def hook(_, args):
                data[key] = args[0][selection].clone()
            return hook
        with self.proj.register_forward_pre_hook(save("x")), \
                self.net.norm.register_forward_pre_hook(save("h")):
            yield data

    @torch.no_grad()
    def training_features(self, skill, items, batch_size=24, *, match_inference=False):
        """Teacher forcing, supervised positions only. Include the stop token."""
        sequences = []
        for row in items:
            prompt = (self.answer_prompt if match_inference else self.prompt)(skill, row["prompt"])
            reply = self.tok.encode(row["target"], add_special_tokens=False) + [self.eos]
            sequences.append((prompt + reply[:-1], reply))
        sequences.sort(key=lambda pair: len(pair[0]))
        chunks = []
        for start in range(0, len(sequences), batch_size):
            batch = sequences[start:start+batch_size]
            ids, mask, positions = self.padded([x for x, _ in batch])
            select = torch.arange(ids.size(1))[None, :] >= ids.size(1) - torch.tensor(
                [len(y) for _, y in batch])[:, None]
            with self.capture(select) as data:
                self.net(input_ids=ids, attention_mask=mask, position_ids=positions, use_cache=False)
            data["targets"] = torch.tensor([t for _, reply in batch for t in reply])
            chunks.append(data)
            if (start // batch_size) % 10 == 0:
                print(f"{skill} training examples encoded: {start+len(batch)}/{len(items)}", flush=True)
        return {k: torch.cat([chunk[k] for chunk in chunks]) for k in chunks[0]}

    def fit(self, data, output, *, steps=240):
        """Learn two low-rank factors with a sampled softmax and hard negatives."""
        x, h, targets = (data[key] for key in ("x", "h", "targets"))
        rng = torch.Generator().manual_seed(SEED)
        a = torch.nn.Parameter(torch.randn(x.size(1), RANK, generator=rng) * 0.003)
        b = torch.nn.Parameter(torch.zeros(RANK, h.size(1)))
        opt = torch.optim.AdamW([a, b], lr=0.002, weight_decay=0.01)
        # Training uses a compact class set. Inference always uses the entire vocabulary.
        vocab = torch.unique(torch.cat([targets, torch.arange(256)]))
        for step in range(steps):
            if step in (0, steps // 2):
                with torch.no_grad():
                    sample = torch.randperm(len(x), generator=rng)[:512]
                    hidden = self.net.norm(h[sample] + x[sample] @ a @ b)
                    top = torch.cat([(part @ self.head.T).topk(5).indices.flatten()
                                     for part in hidden.split(64)])
                    vocab = torch.unique(torch.cat((vocab, top)))
                    head = self.head[vocab]
                    truth = torch.searchsorted(vocab, targets)
            idx = torch.randint(len(x), (128,), generator=rng)
            logits = self.net.norm(h[idx] + x[idx] @ a @ b) @ head.T
            loss = torch.nn.functional.cross_entropy(logits, truth[idx])
            if not torch.isfinite(loss):
                raise ValueError("Non-finite training loss")
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_([a, b], 1.0)
            opt.step()
        config = {"fine_tune_type": "lora", "num_layers": 1, "lora_parameters": {
            "keys": ["mlp.down_proj"], "rank": RANK, "scale": 1.0, "dropout": 0.0}}
        output.mkdir(parents=True, exist_ok=False)
        (output / "adapter_config.json").write_text(json.dumps(config, indent=2) + "\n")
        save_file({self.key+"lora_a": a.detach(), self.key+"lora_b": b.detach()},
                  output / "adapters.safetensors")
        return {"positions": int(len(targets)), "steps": steps, "rank": RANK,
                "trained_parameters": a.numel() + b.numel(), "training_vocab": int(len(vocab))}

    def load_adapter(self, path):
        """Read only a checked, final-layer dense adapter with this exact base."""
        from rankspool.package import verify
        if verify(path)["model_id"] != self.fingerprint:
            raise ValueError("Model fingerprint mismatch")
        config = json.loads((path / "adapter_config.json").read_text())
        params = config["lora_parameters"]
        tensors = load_file(path / "adapters.safetensors", device="cpu")
        keys = [self.key + k for k in ("lora_a", "lora_b")]
        if (params.get("keys") != ["mlp.down_proj"] or config["num_layers"] != 1
                or set(tensors) != set(keys)):
            raise ValueError("Expected an adapter for the last down projection only")
        a, b = (tensors[k].float() for k in keys)
        b = b * params["scale"]
        if (a.shape != (self.proj.in_features, params["rank"])
                or b.shape != (params["rank"], self.proj.out_features)
                or not torch.isfinite(a).all() or not torch.isfinite(b).all()):
            raise ValueError("Adapter shape or value mismatch")
        return a, b

    @torch.inference_mode()
    def generate(self, prompts, variants, limit):
        """Greedy decoding with full-vocabulary logits for every configuration.

        Only the last feed-forward projection changes. All attention keys and
        values for a common token prefix can therefore be computed once. Split
        the cache into separate branches as soon as generated tokens differ.
        """
        ids, mask, positions = self.padded(prompts)
        outputs = {key: [[] for _ in prompts] for key in variants}
        active = [(row, row, key) for key in variants for row in range(len(prompts))]
        cache = None
        for _ in range(limit):
            with self.capture((slice(None), -1)) as features:
                output = self.net(input_ids=ids, attention_mask=mask, position_ids=positions,
                                  past_key_values=cache, use_cache=True)
            cache = output.past_key_values
            states = []
            offset = 0
            # Entries stay grouped by variant after cache branching.
            for key, update in variants.items():
                start = offset
                while offset < len(active) and active[offset][2] == key:
                    offset += 1
                if start == offset:
                    continue
                rows = [entry[0] for entry in active[start:offset]]
                h = features["h"][rows]
                if update is not None:
                    a, b = update
                    h = h + features["x"][rows] @ a @ b
                states.append(self.net.norm(h))
            chosen = torch.cat([(chunk @ self.head.T).argmax(1)
                                for chunk in torch.cat(states).split(96)]).tolist()
            branches, next_active = {}, []
            for token, (parent, row, key) in zip(chosen, active, strict=True):
                if token in self.stops:
                    continue
                outputs[key][row].append(token)
                child = branches.setdefault((parent, token), len(branches))
                next_active.append((child, row, key))
            if not next_active:
                break
            active = next_active
            parents = torch.tensor([p for p, _ in branches])
            cache.batch_select_indices(parents)
            ids = torch.tensor([[token] for _, token in branches])
            mask = torch.cat([mask[parents], torch.ones_like(ids)], dim=1)
            positions = mask.sum(1, keepdim=True)-1
        result = {}
        for key, rows in outputs.items():
            texts = self.tok.batch_decode(rows, skip_special_tokens=False,
                                          clean_up_tokenization_spaces=False)
            result[key] = [(text, len(tokens) == limit)
                           for text, tokens in zip(texts, rows, strict=True)]
        return result


def weighted(adapters, vector):
    """Concatenate scaled factors so the evaluated update matches the package."""
    parts = [(a, b * w) for (a, b), w in zip(adapters, vector, strict=True) if w != 0]
    if not parts:
        return None
    return torch.cat([a for a, _ in parts], dim=1), torch.cat([b for _, b in parts], dim=0)
