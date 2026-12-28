# RankSpool progress

**Updated 28 December 2026 · Private prototype · Apple silicon**

RankSpool packages a learned LoRA adapter, checks which model it belongs to, and restores the previous selection when a change fails. The first test is whether a second process can use an installed package and recover the original behavior on removal.

**Current result** — Two CPU-trained Qwen3 0.6B adapters now run alone and in combination. The combined package scored 47/48 on calendar and 38/48 on support. [Replay the experiment](Learn.html) or [type a new request](Try.command). Native MLX still needs Metal access. [Reproduce the CPU run](README.md#run-the-cpu-demo) · [Raw scores](results/cpu-calendar.json)

## Two-day sprint

The target window runs from 28 to 30 December 2026, Dubai time. This is an engineering estimate for two days of focused work. The ten-phase roadmap remains open beyond that window. A checkbox requires an observed result.

### Day 1 · Make one package work locally

- [x] Check the name on GitHub and PyPI, create the private repository, and exclude local weights and run data.
- [x] Create an isolated Python 3.12 environment for the core. Identify the existing Python 3.11 CPU runtime.
- [x] Fingerprint the local Qwen3 0.6B BF16 and Qwen3 4B 4-bit snapshots.
- [x] Build the package manifest, validate native LoRA matrix pairs and check file digests.
- [x] Install, list, activate, inspect, roll back and unregister local packages.
- [x] Generate 144 training, 18 validation and 48 test requests using disjoint templates and event/day pairs.
- [x] Train a real adapter on CPU. Compare the original model, a three-example prompt and the installed adapter.
- [x] Reject the 0.6B package against the 4B model. Restore the base selection and reproduce the original candidate scores.
- [x] Pass all 21 offline tests with Python 3.12. Record measured scores and limitations.

### Day 2 · Test the limits

- [ ] Confirm native MLX can see Metal. Load the installed 0.6B package and check that the expected layer receives both tensors. Record any conversion differences.
- [ ] Train a separate QLoRA adapter for Qwen3 4B on the scheduled JSON task. Run a short memory and timing check before the full job.
- [ ] Compare base, three-example prompt, adapter and rollback on all 48 cases. Record invalid JSON, field errors, exact matches, peak memory and runtime.
- [x] Score 36 unrelated arithmetic questions and 12 new handwritten calendar messages. Inspect all four missed cancellations from the original run.
- [x] Run the [Mac launcher](Demo.command) from a clean export of the tracked files. The installed adapter reproduced 44/48 and rollback restored 24/48.
- [ ] Repeat in a fresh environment with newly installed dependencies.
- [x] Compare two independently trained packages and a third that combines their updates. Test the standalone replay data, CLI composition, live prompts and rollback.

**Exit test** — A second person can run one example, verify the package against a pinned local model, inspect the score changes and return to the baseline. If Metal remains unavailable, report the CPU result and keep native MLX items open.

## Full roadmap

The time estimates are rough working ranges per phase. Some work can overlap. The research milestones are conditional on the experiments.

| Phase | Scope | Status | Original estimate | Evidence needed to close |
| --- | --- | --- | --- | --- |
| 1 | Project foundation and model identification | Done | 1–2 days | Local CLI, private Git history and distinct fingerprints for two real models |
| 2 | Package format and installation | Done for local v1 | 2–3 days | Versioned installation, malformed package rejection, exact model check and rollback tests |
| 3 | Adapter training and inference | In progress | 3–5 days | CPU adapter reproduced. Verify MLX loading and train an independent 4B adapter |
| 4 | Benchmarking and regression detection | In progress | 4–7 days | Record held-out scores, controls and regressions across base, prompted model, installed skill and rollback |
| 5 | Multiple adapter composition | In progress | 1–2 weeks | Two compatible adapters combined on CPU. Complete the three-skill matrix with all eight configurations |
| 6 | Automatic conflict handling | In progress | 2–4 weeks | Initial regression screen in the lab. Add validation-based weight selection and retest on untouched tasks |
| 7 | Documentation and open-source release | In progress | 4–7 days | Clean install, reproducible benchmarks, license decision, review of data rights and explicit approval to publish |
| 8 | Online package registry | Planned | 2–4 weeks | Versioned upload and retrieval, publisher verification, licensing metadata, withdrawal and offline caching |
| 9 | Desktop interface | Planned | 2–3 weeks | Browse, install, compare and restore a package through the same tested core |
| 10 | Cross-model transfer | Research | 3–12+ months | Compare a transferred ability with direct fine-tuning on a second family, including cost and regressions |

## Experiment log

### 28 December · Calendar intent on Qwen3 0.6B

A fixed prompt requests one of three actions on a fictional calendar. We compare only the model scores for the next tokens `move`, `add` and `cancel`. The test set has 16 requests per action. It holds out two sets of request templates and 16 event/day pairs. The three-example baseline uses one training example per action.

| Configuration | Move | Add | Cancel | Correct | Accuracy |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 8 | 16 | 0 | 24/48 | 50.0% |
| Original with three examples | 16 | 7 | 0 | 23/48 | 47.9% |
| Installed calendar-intent 0.1.0 | 16 | 16 | 12 | 44/48 | 91.7% |
| After removing the adapter hook | 8 | 16 | 0 | 24/48 | 50.0% |

The adapter gained 20 correct answers over the original. Four cancellations still failed. All 144 candidate scores matched the original exactly after detaching the adapter. Independently, the package manager rolled its active selection back to the base model. Generated text, other abilities and other model families remain unmeasured.

- **Environment** — Apple M2 Max, 64 GB unified memory. Python 3.11, PyTorch 2.14.0, Transformers 5.17.0, Safetensors 0.8.0. Local BF16 weights loaded in float32 on four CPU threads.
- **Training** — Rank 4 on the final MLP down projection, 16,384 trainable parameters, 100 optimizer steps and seed 2026. Saved adapter weights occupy 65,744 bytes.
- **Integrity** — The package was reloaded in a new process. A different 4B base was rejected. The original model files were left in place. See [the CPU experiment](examples/cpu_demo.py).
- **Limitations** — The MLX import reported `No Metal device available` in the current execution session. MLX-specific unit tests use a simulated runtime. The forced-choice result covers a narrow, synthetic task. It does not establish general improvements or performance on real schedules.

### 28 December · Two adapters on the same model

[Live demo](Try.command) · [Replay individual examples](Learn.html) · [Experiment source](examples/lab.py)

Both adapters used the same CPU setup, seed and last-layer configuration as the earlier test. Each saw 144 synthetic training requests. The support test held out both phrasing and products. The calendar benchmark reuses the previous 48 cases, so this comparison is exploratory. The 12 handwritten requests are separate. Each task offers exactly three candidate tokens.

| Task | Original | Calendar only | Support only | Both | Restored |
| --- | ---: | ---: | ---: | ---: | ---: |
| Calendar | 24/48 | 44/48 | 24/48 | 47/48 | 24/48 |
| Support | 16/48 | 16/48 | 36/48 | 38/48 | 16/48 |
| Everyday calendar wording | 5/12 | 9/12 | 5/12 | 9/12 | 5/12 |
| Arithmetic control | 13/36 | 12/36 | 13/36 | 13/36 | 13/36 |

- **Composition** — A rank-8 candidate combines two rank-4 updates at equal weight. Its weights occupy 131,280 bytes. The CLI produced the same bytes as the experiment. The base snapshot ID is `c375bb11837ecc022d220af787267b909b3672fea445e5bc5f7f177f0d0a4e2a`.
- **Regressions** — Compared with the original, the combined adapter fixed 24 calendar labels and broke one. It fixed 23 support labels and broke one. It also changed seven handwritten cases for the better and three for the worse. A support request about reversing a courier fee changed from billing to delivery. All four previous calendar cancellation misses became correct, but a new Sunday demo was labeled move instead of add.
- **Control** — Calendar alone lost one arithmetic answer. Both together matched the original choices. With only 36 questions and low baseline accuracy, the control cannot establish that wider abilities are intact.
- **Decision** — The preselected equal weights cleared the two-task gain and arithmetic thresholds for further testing. The experiment does not select a deployment default. After rollback, all 432 candidate scores were identical to the original. The private test store ended on the base model.
- **Verification** — 32 tests passed under Python 3.11 with CPU dependencies. The launcher was exercised with three live requests. The saved walkthrough data matches the measured report and the script passed syntax checks. Local browser preview was restricted, so the visual layout is unverified.

### Next composition experiment for phases 5 and 6

Start with `math-core`, `code-python` and `structured-output` on a single pinned base. Target 1,000 training examples per skill. Keep examples, templates and test items separated. Score all eight configurations and verify rollback. Evaluate code in an isolated runner before using generated programs.

For each task with a positive solo gain, the provisional target is to preserve at least 95% of that gain after composition. Report raw scores where the solo gain is zero or negative. Limit loss on unrelated tasks to two percentage points and report uncertainty on an adequately sized test set. The 48-case smoke test is too small to establish that limit.

## How to maintain this document

Update the date, relevant checklist and phase row in the same change as the implementation. Link the command or test and the observed result. Keep failures visible. Append a dated entry for each experiment, including model revision, test counts, configuration and remaining limitations. Keep model files, raw training data and private paths out of Git.
