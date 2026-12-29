# Qwen3 4B experiments

The CPU experiment measures intent classification. [CPU JSON generation](../docs/calendar_json_cpu.md) separately checks the existing intent package on complete calendar replies. The native MLX experiment trains a dedicated JSON adapter and needs an Apple silicon session with Metal access. These experiments work with local model files, synthetic data and their own RankSpool stores. Run the commands from the repository root.

## CPU classification on the 4-bit snapshot

The [29 December result](../results/quantized.json) used Python 3.11, PyTorch 2.14.0 and Transformers 5.17.0. Use the [CPU environment](../docs/studio.md#run-the-cpu-demo) and select a fresh output folder.

```sh
export MODEL="$HOME/.lmstudio/models/lmstudio-community/Qwen3-4B-MLX-4bit"
python -m examples.quantized_lab --model "$MODEL" --output runs/quantized-1
```

The [CPU runner](quantized_lab.py) expects one local `model.safetensors` file, tied embeddings and affine 4-bit weights in groups of 64. It expands one block at a time to float32. It caches the inputs to the final down projection and the residuals before the final normalization. The two rank-4 updates learn from 144 requests apiece, using 100 Adam steps with seed 2026. Only training examples contribute to optimization. The two updates are also combined at equal strength into a rank-8 package.

Each configuration scores three possible next tokens on the same 144 held-out or handwritten requests. The reports count changes to correct and incorrect answers separately.

| Task | Base | Calendar | Support | Both | Restored |
| --- | ---: | ---: | ---: | ---: | ---: |
| Calendar | 16/48 | 32/48 | 16/48 | 33/48 | 16/48 |
| Support | 27/48 | 27/48 | 35/48 | 35/48 | 27/48 |
| Arithmetic control | 12/36 | 12/36 | 12/36 | 12/36 | 12/36 |
| Handwritten calendar | 5/12 | 6/12 | 5/12 | 5/12 | 5/12 |

The combination fixed 34 task answers and broke nine. On the handwritten examples, three gains and three regressions canceled out. All 432 candidate scores matched exactly after rollback from the same cached features. The original weights stayed frozen. This test measures classification on a narrow task and gives no evidence about unrestricted JSON generation.

The first run saved every prediction and passed the rollback checks before an error in the aggregate writer. The corrected writer regraded all 144 saved rows against the original requests and labels. A fresh run with the corrected writer reproduced every aggregate score in 101.6 seconds, including 83.02 seconds for encoding. Peak process resident memory was 3,572,531,200 bytes (3.33 GiB). Individual predictions stay in the selected output folder.

## Measured results on 29 December

[Attachment reports](../results/native_attachments.json) · [Native run with all 192 outputs](../results/native_calendar.json) · [Offline regrading tests](../tests/test_native_results.py)

Studio ran the tests on an M2 Max using MLX 0.32.2 and MLX-LM 0.31.3. The original 0.6B calendar package loaded two rank-4 matrices on layer 27. The combined 4B package loaded two rank-8 matrices on layer 35. Both checks used the final down projection. Both pairs matched the saved values with zero absolute difference, retained their original data types, produced finite outputs and rolled back. These checks establish native loading. The earlier classification scores came from CPU.

### Calendar JSON on Metal

A separate Qwen3 4B 4-bit adapter trained on 144 fictional requests with 18 validation examples and 48 held-out tests. Only 0.721 million parameters were trainable. MLX attached all 24 tensors on the four final layers with zero measured change. The table counts exact objects and individual matching fields out of 48 per condition. Every response parsed as JSON and contained exactly the four required keys.

| Condition | Exact | Action | Event | Day | Time | Seconds | Peak MLX allocation |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 38 | 48 | 48 | 38 | 46 | 34.51 | 2.43 GiB |
| Three examples | **46** | 46 | 48 | 46 | 48 | 43.43 | 2.61 GiB |
| JSON adapter | 38 | 48 | 48 | 38 | 43 | 33.40 | 2.46 GiB |
| Restored | 38 | 48 | 48 | 38 | 46 | 30.73 | 2.43 GiB |

All 16 additions and 16 moves were correct throughout. The three demonstrations improved cancellations from 6/16 to 14/16. For example, one remaining error returned an unsupported `keep` action for Monday when asked to keep Monday's call and cancel Tuesday's. The trained package fixed one case and introduced a new failure. Prefer three examples for this task until another candidate improves on independent prompts. The live comparison sends no instructions to a calendar service.

The two-step trial took 1.70 seconds, training took 68.49 seconds and the attachment check took 0.72 seconds. The seven measured stages totalled 212.98 seconds (3m 33s). Setup, packaging and process startup are excluded. Peak MLX allocation was 2.65 GiB. All 48 restored responses matched the original raw strings. The [CPU JSON run](../docs/calendar_json_cpu.md) expands weights to float32 and tests a different intent-only adapter. Its baseline and the native baseline are separate measurements.

### Run from Studio

Open **Benchmarks → Apple silicon tests** in the checkout. Choose **Train and test** to run the same pipeline. Use **Stop** to terminate a running job from the window that started it. Reopening Studio displays the most recent status for each task. Check the log in the displayed `runs/mlx-studio-…` directory for interrupted jobs. The **Calendar JSON · 4B MLX** Playground tab uses the most recent completed Studio run with a valid package. Requests are sent to the local inference process via standard input.

## Native Metal verification and JSON training

Prepare a separate environment once if you don't already have one. Package installation needs a package index or locally cached wheels. The experiments themselves work offline.

```sh
python3.12 -m venv .venv-mlx
.venv-mlx/bin/python -m pip install -e '.[mlx]'
./MLX.command --check-inputs
./MLX.command --preflight
```

The launcher defaults to the LM Studio path shown above. Set `RANKSPOOL_4B_MODEL` for a different folder. Use standard Qwen3 snapshots without custom model or tokenizer code.

`--check-inputs` fingerprints the snapshot and checks the training, validation and test examples with its local tokenizer. For each request, the prompt with thinking disabled must match the beginning of the full conversation. The rest must decode to the exact expected JSON and fit the 80-token answer budget. With `--package`, this command checks the package digest, fingerprint and final-layer matrix dimensions instead. Neither check imports MLX or runs inference.

On 29 December, all 210 examples passed the file checks. The longest full conversation used 152 of 512 tokens and the longest target used 33 of 80. The 0.6B calendar package and combined 4B intent package passed their respective input checks.

`--preflight` additionally runs a GPU operation and checks MLX-LM. If the system reports no Metal device, open Terminal on the Mac in a session with GPU access. MLX 0.32.2, 0.32.5 and 0.33.0 all stopped during Metal initialization in the restricted session, before device selection. The Studio run on the same Mac had Metal access and completed both attachment checks, training and generation.

To verify a CPU-trained package with MLX, point the following command at its matching model. The [CPU demo](../Demo.command) prints a results path. Set `RUN` to the folder containing that file and the `skill` directory.

```sh
export SMALL="$HOME/.lmstudio/models/lmstudio-community/Qwen3-0.6B-MLX-bf16"
./MLX.command --model "$SMALL" --package "$RUN/skill" --check-inputs
./MLX.command --model "$SMALL" --package "$RUN/skill"
```

This checks the exact model fingerprint and the final layer's two tensor shapes, installs and activates the package, compares every loaded adapter value with its saved value, checks finite logits and restores the base selection. A composed package from the CPU experiment can also be checked with the corresponding 4B model.

To start the native JSON benchmark, double-click [MLX.command](../MLX.command) or run it without options.

```sh
./MLX.command
```

The [native runner](native_mlx.py) first trains a disposable two-step trial. It stops before full training if the trial exceeds 8 GiB of peak MLX allocations. This check does not cap system memory. A fresh training run then uses 150 steps, batch size 1, rank 8 and four final layers on the 4-bit model. The package retains only the inference settings.

Each of the four conditions generates replies for the same 48 test cases, using greedy decoding with an 80-token budget. The report records exact objects, field matches, invalid JSON, wrong keys or values, per-stage MLX peak allocations and elapsed time. Rollback passes only if all 48 original raw responses return byte for byte. The printed folder under `runs/` contains `smoke.json`, `answers.json`, the local package and a final `report.json` after success.
