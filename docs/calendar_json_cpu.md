# Calendar JSON generation on CPU

**Use three demonstrations for this task.** Qwen3 4B produced 46 correct calendar objects out of 48 with three examples, 40 without examples and 23 with the calendar intent adapter. The adapter turned all 16 moves into additions. Keep that package scoped to action classification.

[Results and all 192 generated responses](../results/calendar_json_cpu.json) · [Experiment](../examples/calendar_json_cpu.py) · [Tests](../tests/test_calendar_json_cpu.py)

## Findings on 29 December 2026

| Condition | Exact | Action | Event | Day | Time | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 40/48 | 48 | 48 | 40 | 47 | 64.40 |
| Three examples | 46/48 | 46 | 48 | 46 | 48 | 104.25 |
| Intent adapter | 23/48 | 32 | 47 | 40 | 45 | 65.75 |
| Restored | 40/48 | 48 | 48 | 40 | 47 | 63.95 |

All 192 responses parsed as JSON with the expected keys. Field counts are out of 48. Rollback regenerated all 48 original responses byte for byte. The complete run on an M2 Max CPU took 308.30 seconds and peaked at 23.55 GiB of process resident memory. Per-condition times include prompt preparation and decoding. The full run also includes model loading, fingerprint checks, package operations and scoring.

The original model correctly handled all 16 additions and 16 moves. All eight errors were cancellations. Five selected the day the user wanted to keep, and three lowercased the correct day. One of the five wrong-day answers also emitted the string `"null"` in place of JSON `null`.

Showing three examples fixed six mistakes and introduced none. Both remaining errors chose the event that should stay and returned the unsupported action `keep`. For example, “Keep Monday's call, but call off the one on Tuesday” produced `keep` on Monday. The expected action was `cancel` on Tuesday. A syntactically valid response still needs its action and target checked.

The intent adapter broke 17 previously correct answers and fixed none. Alongside the 16 moves, one cancellation became incorrect. This is why a gain on the earlier three-choice action test needs a separate check on the full output.

## What the benchmark measures

The earlier [classification benchmark](../results/quantized.json) compared only the three action tokens. This experiment lets Qwen3 4B generate up to 80 tokens from its full vocabulary, greedily, with thinking disabled. The 48 fictional English requests reuse the calendar test split. Both request templates and event/day pairs are held out from training. This split was already used for classification, so the measurements describe these cases only.

The original model and the adapted model get the same system and user turns. The three-example condition adds one training demonstration per action to the original model. Every condition uses the same [strict scorer](../examples/calendar_demo.py). It rejects extra commentary, duplicate keys and invalid JSON numbers. Exact success requires only the four requested keys and the correct values for all four. Formatting and key order can vary. Field matches count only valid objects with the correct set of keys.

The adapter is the existing rank-four calendar intent package. It was optimized to distinguish three action labels. The run evaluates whether that training helps complete JSON generation. It does not train a new adapter. The separate [MLX benchmark](../examples/MLX.md) trains against the full JSON answers.

## Reproduce locally

Use the [CPU environment](studio.md#run-the-cpu-demo) from the checkout and a local Qwen3 4B MLX 4-bit snapshot. The runner expands weights to float32 and keeps them in RAM while generating answers. Allow at least 32 GiB of available memory. Pick fresh output folders for both commands. If the first experiment is already available, use its calendar package and skip the first command.

```sh
export MODEL="$HOME/.lmstudio/models/lmstudio-community/Qwen3-4B-MLX-4bit"
python -m examples.quantized_lab --model "$MODEL" --output runs/4b-repeat
python -m examples.calendar_json_cpu --model "$MODEL" \
  --package runs/4b-repeat/calendar --output runs/calendar-json
```

The output directory contains the generated text for each condition, the synthetic splits, an isolated package store and `report.json`. The runner verifies the package against the model fingerprint, activates the package for the adapter condition and removes the update before regenerating all 48 answers. A changed response after rollback fails the run.
