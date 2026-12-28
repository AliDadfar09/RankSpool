# RankSpool

Package a local LoRA adapter, check its exact base model and roll back to a previous version. The name comes from the low-rank matrices in LoRA and a spool of interchangeable material.

[Progress and ten-phase roadmap](PROGRESS.md) · [First benchmark](results/cpu-calendar.json)

**Private prototype · macOS · Python 3.11+**

The local package manager runs with the Python standard library. It supports multiple installed versions and a single active adapter per base model. It never overwrites the original model. The CPU example runs offline with PyTorch. Native MLX inference still needs a live Metal test.

## Start here

**Qwen is the AI. RankSpool manages the small files that change how Qwen answers.** The CPU demo trains only a pair of small matrices inside the final layer. Each adapter learns from 144 labeled requests. The rest of Qwen stays fixed.

| What you want to do | Open on your Mac |
| --- | --- |
| See what happened without loading a model | [Learn.html](Learn.html) replays 144 fictional cases with filters for fixed answers and new mistakes |
| Type a message and see five predictions | [Try.command](Try.command) uses the local Qwen3 0.6B snapshot and the CPU dependencies below |
| Watch one skill train, install and roll back | [Demo.command](Demo.command) runs the original calendar experiment in an isolated store |

Open the local files in Finder. GitHub shows the source code. The live demo needs the full checkout. The HTML walkthrough works alone and has no external dependencies.

### Your first example

Open **Try.command**, type **1** and press Return. Enter the following sentence.

> Keep Monday's call, but call off the one on Tuesday.

In the recorded run, Qwen chose **add** on its own, **move** with the calendar skill, **add** with the support skill, **cancel** with the combined package and **add** after removal. Now try “Please fit in a new demo on Sunday at 6 pm.” The combination actually made that answer worse. Use **2** for support tickets or **Q** to exit.

The program only compares three possible words per request. It cannot edit a calendar, open a ticket or answer arbitrary questions. Each comparison temporarily attaches the selected weights, then releases them. It leaves LM Studio and the normal RankSpool selection alone.

## Run the CPU demo

On a Mac with the unquantized Qwen3 0.6B BF16 snapshot and the CPU dependencies already installed, double-click **Demo.command** in Finder or run this from the checkout.

```sh
./Demo.command
```

The launcher looks for the model under `~/.lmstudio/models/lmstudio-community/Qwen3-0.6B-MLX-bf16`. Set `RANKSPOOL_MODEL` to override it. It creates a fresh, isolated store under `.local-demo/` for each run. Neither the model nor the demo data is downloaded. It does not access your calendar.

To prepare a separate environment on another Mac with Python 3.11 and internet access, run the following once.

```sh
python3.11 -m venv .venv-cpu
.venv-cpu/bin/python -m pip install -e '.[cpu]'
./Demo.command
```

The demo trains a small rank-4 update, packages it, activates it, reloads it in another process and verifies rollback. On 48 synthetic requests the original Qwen3 0.6B chose the right action 24 times, the three-example prompt 23 times, and the installed adapter 44 times. This compares just three possible next tokens. See [method and limits](PROGRESS.md#experiment-log).

## Combine two learned skills

The first run of `./Try.command` creates `runs/lab-1` if needed. Subsequent launches reuse those local packages. To independently retrain both skills on an unquantized Qwen3 0.6B snapshot, choose a fresh output directory and use a Python environment with the CPU dependencies.

```sh
export MODEL="$HOME/.lmstudio/models/lmstudio-community/Qwen3-0.6B-MLX-bf16"
python -m examples.lab --model "$MODEL" --output runs/repeat
RANKSPOOL_RUN=runs/repeat ./Try.command
```

The lab trains two separate adapters, installs both in an isolated store, and builds a third package from their weighted sum. It activates one package at a time. Each condition answers the same questions. Inspect `runs/repeat/report.json` for every choice and the count of previous answers fixed or broken. The synthetic examples and model files remain local.

To compose compatible packages directly, use the following after the experiment.

```sh
python -m rankspool compose runs/repeat/calendar-skill runs/repeat/support \
  --model "$MODEL" --weights 1 1 --name combined-intent --version 0.1.0 --output runs/new-pair
```

The command writes a new candidate and leaves the current selection unchanged. Both inputs must target matching layers on the same pinned model, using dense two-dimensional float32 LoRA weights with explicit targets. We concatenate the two updates so the ranks add together. A valid file can still change correct answers. Inspect both tasks and an independent control before adopting it.

## Manage a package

Run these commands from the checkout with Python 3.11 or later. Set `MODEL` and `ADAPTER` to existing local directories. The optional `RANKSPOOL_HOME` overrides the default store at `~/.rankspool`.

```sh
export RANKSPOOL_HOME="$PWD/.rankspool"
python3 -m rankspool model-id --model "$MODEL"
python3 -m rankspool pack "$ADAPTER" --name calendar --version 0.1.0 --model "$MODEL" --output runs/calendar
python3 -m rankspool verify runs/calendar --model "$MODEL"
python3 -m rankspool install runs/calendar --model "$MODEL"
python3 -m rankspool activate calendar@0.1.0 --model "$MODEL"
python3 -m rankspool list
python3 -m rankspool current --model "$MODEL"
python3 -m rankspool rollback --model "$MODEL"
python3 -m rankspool remove calendar@0.1.0
```

- A package contains `skill.json`, `adapter_config.json` and `adapters.safetensors`. Only these three files are accepted. Native LoRA matrices must be paired and agree with the declared rank.
- The model identifier covers weights, tokenizer, configuration and recognized template files. Verification reads the weights each time. Moving an unchanged model directory preserves its identifier.
- Installation records a version without activating it. Install a new version under a new number, then activate it. Rollback selects the preceding version or the base model. Removal unregisters inactive versions and retains their cached files.
- Use trusted model and adapter sources. Checksums detect changes. They cannot prove the publisher's identity, the claimed training model or the quality of a package. Review training configuration for local paths before distribution.

## Native MLX experiment

This path requires Metal access and is pending live validation. Use a compatible local 4-bit Qwen3 4B model in `MODEL`. The adapter here learns a complete JSON response, a separate task from the three-choice CPU demo.

```sh
python3.12 -m venv .venv-mlx
source .venv-mlx/bin/activate
python -m pip install -e '.[mlx]'
export MODEL="$HOME/.lmstudio/models/lmstudio-community/Qwen3-4B-MLX-4bit"
export RANKSPOOL_HOME="$PWD/.rankspool"
export HF_HUB_OFFLINE=1
python examples/calendar_demo.py prepare data/calendar
python -m mlx_lm.lora --model "$MODEL" --train --data data/calendar --mask-prompt \
  --num-layers 4 --batch-size 1 --iters 150 --adapter-path adapters/calendar
rankspool pack adapters/calendar --model "$MODEL" --name calendar-json --version 0.1.0 --output runs/calendar-json
rankspool install runs/calendar-json --model "$MODEL"
rankspool activate calendar-json@0.1.0 --model "$MODEL"
python examples/calendar_demo.py score data/calendar --model "$MODEL"
python examples/calendar_demo.py score data/calendar --model "$MODEL" --few-shot 3
python examples/calendar_demo.py score data/calendar --model "$MODEL" --adapter "$(rankspool current --model "$MODEL")"
rankspool rollback --model "$MODEL"
```

For interactive generation, use `rankspool run --model "$MODEL" "Your prompt"`. Each invocation loads a fresh model with the current selection. The selection applies to RankSpool. It does not alter LM Studio or other running applications.

## Verify the core

```sh
python3 -m unittest discover -s tests -v
python3 -m rankspool --help
```

The offline suite covers package integrity, version conflicts, runtime selection, rollback and deterministic dataset splits. Model calls in unit tests are simulated. Use the demo for a real CPU test.

[MLX-LM training guide](https://github.com/ml-explore/mlx-lm/blob/main/mlx_lm/LORA.md) · [LoRA paper](https://arxiv.org/abs/2106.09685)
