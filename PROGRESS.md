# RankSpool progress

**Updated 28 December 2026 · Private prototype · Apple silicon**

RankSpool packages small learned changes to a local AI model. It tests whether those changes work together and switches packages without rewriting the original model.

**Latest result** — RankSpool chose the correct route on **120 of 128** unseen questions (93.8%). Automatic selection answered **50 of 96** skill questions correctly with the model alone and **66 of 96** with exact math checks. The earlier manual system got 42 of those same 96 correct. The other 32 prompts tested when to leave the base model active.

[See the new comparison](#automatic-selection-on-a-second-blind-set) · [Replay the 128 questions](Routing.html) · [Try it live](Skills.command)

**Earlier three-skill result** — The checked plan answered **161/192** math, Python and JSON questions correctly (83.9%). The original model scored 54/192, enabling all three scored 151/192 and the first blend scored 146/192 on the same fresh questions. All 24 unrelated outputs matched the original. In this earlier run the application supplied the task label. Math was the weakest skill.

[Read the comparison](#three-skill-experiment) · [Open the offline replay after cloning](Compare.html) · [Try a question on your Mac](Skills.command) · [Run instructions](README.md#try-three-skills)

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

### Three additional skills and automatic conflict resolution

- [x] Train and package math, Python and JSON on the same verified model with 1,008 examples per skill.
- [x] Grade generated answers and compare all eight on/off configurations, with independent control questions.
- [x] Calibrate math and evaluate 19 configurations. Freeze the first decision before the 318-prompt test.
- [x] Add a second validation check after the first blend failed to generalize. Freeze and compare both plans on 216 fresh prompts.
- [x] Install the chosen packages in isolation, reproduce the decision through the CLI and check rollback for each package.
- [x] Add the offline walkthrough, a live Mac launcher and a clone helper for the standard GitHub folder.
- [x] Train math-core 0.3.0 on 2,048 examples. Select strength using 192 validation prompts only.
- [x] Infer the task from text, fall back to base Qwen on uncertain requests and offer explicit overrides.
- [x] Compare against the previous labelled and automatic systems on two disjoint sets of 256 and 128 prompts. Score the calculator separately.
- [x] Exercise live questions and verify the recorded outputs, route counts and corrections in an offline replay.
- [ ] Expand testing to real requests, stronger unrelated controls and additional model families.

**Exit test** — A second person can run one example, verify the package against a pinned local model, inspect the score changes and return to the baseline. If Metal remains unavailable, report the CPU result and keep native MLX items open.

## Full roadmap

The time estimates are rough working ranges per phase. Some work can overlap. The research milestones are conditional on the experiments.

| Phase | Scope | Status | Original estimate | Evidence needed to close |
| --- | --- | --- | --- | --- |
| 1 | Project foundation and model identification | Done | 1–2 days | Local CLI, private Git history and distinct fingerprints for two real models |
| 2 | Package format and installation | Done for local v1 | 2–3 days | Versioned installation, malformed package rejection, exact model check and rollback tests |
| 3 | Adapter training and inference | In progress | 3–5 days | CPU adapter reproduced. Verify MLX loading and train an independent 4B adapter |
| 4 | Benchmarking and regression detection | In progress | 4–7 days | Record held-out scores, controls and regressions across base, prompted model, installed skill and rollback |
| 5 | Multiple adapter composition | In progress | 1–2 weeks | All eight configurations tested twice on CPU. Verify a second model and native MLX |
| 6 | Automatic conflict handling | In progress | 2–4 weeks | Inference from text and fallback tested on two blind sets. Validate on real prompts and additional languages |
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

### Three-skill experiment

**28 December · Qwen3 0.6B BF16 on an M2 Max** · [Run it](README.md#try-three-skills) · [Replay the first test](results/three-skills/FirstRun.html) · [Replay the follow-up](Compare.html) · [Aggregate results](results/three-skills)

Qwen generates each answer one token at a time. A skill is a small pair of trained matrices that changes the model's final feed-forward layer. RankSpool checks the model and packages, applies a measured combination, or loads just the individual skill for the task. Each task is supplied by the caller. The engine chooses weights from validation results before it sees test answers.

- **Training.** The local CPU run used four threads, Python 3.11, PyTorch 2.14.0, Transformers 5.17.0, seed 2026 and 240 optimizer steps per skill. Each rank-16 package learned 65,536 parameters on 1,008 synthetic examples. Each weights file is 262,360 bytes. Training took 2 minutes 36 seconds including startup. [Training metadata](results/three-skills/training.json)
- **Generation.** Training used a sampled vocabulary with difficult alternatives from Qwen. Testing decoded greedily over the full vocabulary. Math and control had 12 tokens each, Python 32 and JSON 28. Reaching the cap counts as failure. Shared-prefix decoding matched independent uncached generation on all nine prompt and configuration pairs checked.
- **Grading.** Math needs an exact integer for one operation or a one-step equation. Python must implement a short function of x, or repair one incorrect operation. A restricted syntax tree evaluator checks behavior on 17 integer inputs from −8 to 8 without executing model-generated code. JSON must parse directly and contain exactly the expected item string and integer quantity. The controls use capitals and antonyms with one reference answer each.
- **Selection.** The initial validation has 48 cases per skill and 30 controls. The resolver tries the base, three individual packages, three pairs, all three and 11 other strengths. A candidate must retain 95% of each positive solo gain, avoid falling below the base on any skill and lose at most two percentage points on controls. If no combination passes, a task can use its own adapter or stay on the base. The original model files and normal activation history remain untouched.

#### Initial failure and calibration

With the original prompt, the math package produced valid integers on 48/48 validation cases and got just 1 right. Adding all three original packages at full strength dropped both Python and JSON to 0/48. Before testing, we added the same `Result: ` cue for every math configuration, including the base. The base reached 27/48 and the unscaled math package reached 37/48. Validation chose 10% strength for math, tied at 39/48 with 20%. We kept the smaller scale and left Python and JSON unchanged. All tables use these calibrated packages. [Scale sweep](results/three-skills/calibration.json)

#### First held-out test

The resolver selected a single rank-48 combination with half the strength of each calibrated package. On validation this scored 39/48 math, 48/48 Python, 44/48 JSON and 7/30 controls. It looked promising, but its Python repairs failed on new wording. It repaired 25/48, compared with 48/48 using Python alone. [First decision](results/three-skills/first/policy.json) · [First test](results/three-skills/first/test.json)

| Configuration | Math | Python | JSON | Three skills | Controls |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 45/96 | 51/96 | 0/96 | 96/288 (33.3%) | 15/30 |
| Math | 69/96 | 56/96 | 0/96 | 125/288 (43.4%) | 12/30 |
| Python | 68/96 | 95/96 | 66/96 | 229/288 (79.5%) | 14/30 |
| JSON | 62/96 | 46/96 | 88/96 | 196/288 (68.1%) | 10/30 |
| Math + Python | 69/96 | 95/96 | 50/96 | 214/288 (74.3%) | 15/30 |
| Math + JSON | 63/96 | 48/96 | 75/96 | 186/288 (64.6%) | 12/30 |
| Python + JSON | 64/96 | 95/96 | 88/96 | 247/288 (85.8%) | 14/30 |
| All three | 63/96 | 95/96 | 82/96 | 240/288 (83.3%) | 14/30 |
| First blend | 68/96 | 72/96 | 80/96 | 220/288 (76.4%) | 15/30 |

The original model produced no directly usable JSON. Removing a complete Markdown code fence before grading recovered 68/96 correct objects. This extra measurement distinguishes formatting gains from better field extraction. The optional calculator independently solved 96/96 of the first math questions. Neither adjustment contributes to the table.

#### Second check and fresh test

After the first test exposed the problem, we changed the resolver. We retained the first test as evidence and used a new 112-question validation set to check the original winning weights once. The second check can reject the proposed combination. It cannot search for a replacement blend. A solo skill must improve on at least one validation set and regress on neither. The decision uses no test scores.

On that check, the blend got 12/32 math compared with 13/32 for math alone, and 30/32 JSON compared with 32/32 for JSON alone. Both fell below the retention threshold. The engine selected three separate packages and the unmodified base for unrelated or unknown tasks. The follow-up test compares that frozen decision with the first proposal on exactly the same 216 new questions. [Validation and confirmation](results/three-skills/valid.json) · [Final decision](results/three-skills/policy.json) · [Follow-up test](results/three-skills/test.json) · [Fixed and broken answers](results/three-skills/comparison.json)

| Configuration | Math | Python | JSON | Three skills | Controls |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 22/64 | 32/64 | 0/64 | 54/192 (28.1%) | 13/24 |
| Math | 36/64 | 32/64 | 0/64 | 68/192 (35.4%) | 16/24 |
| Python | 34/64 | 64/64 | 49/64 | 147/192 (76.6%) | 14/24 |
| JSON | 33/64 | 32/64 | 61/64 | 126/192 (65.6%) | 10/24 |
| Math + Python | 36/64 | 64/64 | 21/64 | 121/192 (63.0%) | 17/24 |
| Math + JSON | 33/64 | 32/64 | 55/64 | 120/192 (62.5%) | 10/24 |
| Python + JSON | 32/64 | 64/64 | 60/64 | 156/192 (81.2%) | 10/24 |
| All three | 32/64 | 64/64 | 55/64 | 151/192 (78.6%) | 14/24 |
| First blend | 35/64 | 57/64 | 54/64 | 146/192 (76.0%) | 14/24 |
| Checked plan | 36/64 | 64/64 | 61/64 | 161/192 (83.9%) | 13/24 |

The checked plan gained 15 answers over the first blend and 10 over using all three packages at once. It exceeded the best fixed pair by five. It preserved each solo score by using the supplied task tag, and all 24 control outputs matched the original word for word. Of the 107 additional correct skill answers over the base, 14 were math, 32 Python and 61 strict JSON. No correct baseline response became incorrect on this sample.

- **Math** scored 23/32 on ordinary calculations and 13/32 on equations. Of the 28 misses, 22 had a wrong value, four had invalid formatting and two reached the token limit. The separate calculator recognized none of the fresh phrasings. Its grammar needs broader coverage.
- **Python** passed 32/32 short writing and 32/32 repair cases. The original scored 32/64 in total. These affine functions exercise only addition, subtraction and multiplication with one input.
- **JSON** got all 64 structures right and missed three values. If the grader strips Markdown fences, the original recovers 51/64 correct answers while the checked plan stays at 61/64. Ten additional field-level successes remain under that comparison.
- **Reproduction** used 81.2 seconds for initial validation, 39.4 seconds for the additional check and 91.7 seconds for the fresh test, excluding setup and calibration. The first test took 154 seconds while other checks were running. Times depend on CPU load. A fresh launch should take about 7–12 minutes with the model and dependencies in place.
- **Verification** covered 89 tests under Python 3.11 with the trained packages. Each solo activation reproduced the source package and each rollback restored the same three baseline generations and cutoff flags in a reopened store. The live launcher answered all three examples. A simulated browser checked 117 example states per replay. Visual rendering in a browser remains unverified.

**Limits.** Prompts and targets are disjoint by split, but all come from a small synthetic generator. Fresh math uses larger numbers to avoid reusing answers. Compare configurations within a table. The tests do not establish general coding, reasoning, or math ability. The control sample cannot establish a two-point guarantee. These older scores assume manual task selection. Native MLX execution remains open.

**Next experiment.** Lock the current plans and compare them on independently written, multi-step requests, additional JSON schemas and a larger unrelated test set. Measure tagging mistakes separately from adapter mistakes before considering automatic use in a chat app.

### Automatic task recognition and math v0.3

**28 December 2026 · First blind test** · [Frozen inputs](results/automatic/first/frozen.json) · [Measured counts](results/automatic/first/summary.json) · [Math validation](results/automatic/math-validation.json)

The Mac trained a new rank-16 math adapter on 2,048 practice examples in 57.5 seconds. Training now includes the same answer prefix as inference. The curriculum includes negative values, equations, multiple operations and word problems. At 360 optimizer steps, 65,536 parameters changed. Validation compared 11 strengths on 192 other prompts. Scale 1.0 led with 119 correct, versus 76 with v0.2 and 66 with the base. The new version only replaces its measured predecessor after a strict validation win. The old plan remains available.

A rule-based recognizer reads the request text, chooses math, Python, JSON or base Qwen, and gives a reason. A separate exact parser can check supported integer results. Only the checked column below includes any calculator corrections. The automatic runs receive no task labels. The labelled comparisons use the expected task and matching format instructions for every example.

| First set | Base with label | Prior with label | New with label | Prior auto | New auto | Auto with checks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Math | 19/96 | 25/96 | 44/96 | 18/96 | 35/96 | 65/96 |
| Python | 27/48 | 44/48 | 44/48 | 43/48 | 43/48 | 43/48 |
| JSON | 0/48 | 41/48 | 41/48 | 40/48 | 40/48 | 40/48 |
| Total | 46/192 | 110/192 | 129/192 | 101/192 | 118/192 | 148/192 |

The first recognizer routed 233/256 requests correctly. It missed 18 math, three Python and one JSON request, and mistook a complaint for an order. All 40 unrelated controls stayed on base Qwen. Only 2/40 met the strict one-word control grading rule. The general prompt often produced sentences, so the control score measures format as well as knowledge. The other 24 prompts tested abstention only. The parser checked 43 answers and corrected 30 without breaking a previously correct one. Compared with the previous labelled system, the final answers fixed 50 cases and broke 12.

### Automatic selection on a second blind set

**28 December 2026 · Qwen3 0.6B · M2 Max CPU** · [Offline replay](Routing.html) · [Previous routing rules](results/automatic/before/summary.json) · [Revised routing rules](results/automatic/final/summary.json) · [Frozen inputs](results/automatic/final/frozen.json)

**What changed.** The first run exposed confusion between the topic of a question and its requested output. The revised rules give more weight to the requested action, distinguish complaints from orders and recognize arithmetic embedded in conversational phrasing. The calculator accepts only expressions and word problems it can parse completely. It uses exact fractions and declines unsupported or non-integer answers. The first test became a development set after we examined its errors. The figures below use a separate 128-prompt test.

**Procedure.** We froze the recognizer, the math checker and the second set before scoring. The two sets contain 384 distinct prompts. Tests check normalized prompts against the prior training and evaluation sets. Integer answers can recur. The recognizer sees only the question. We grouped questions by predicted task, generated answers, then used labels for the separate manual comparisons and scoring. The revised automatic run took 43.3 seconds after setup. We replayed the same prompts with the [first implementation](https://github.com/AliDadfar09/RankSpool/commit/e105bd1424b84c1454fd8cf3931d86250f0a4fc0), changing only the evaluation dataset import. All 128 prompts, gold labels and outputs of the three labelled conditions matched between runs.

| Which skill did RankSpool choose? | First rules | Revised rules |
| --- | ---: | ---: |
| Math | 39/48 | 43/48 |
| Python | 20/24 | 21/24 |
| JSON | 23/24 | 24/24 |
| Base for unrelated controls | 16/16 | 16/16 |
| Base for unclear or unsupported requests | 16/16 | 16/16 |
| **Correct routes** | **114/128 (89.1%)** | **120/128 (93.8%)** |

The eight remaining mistakes were missed activations. The base model answered five math and three Python requests. There were no wrong specialist choices on this set. The base responses for all 16 control questions were identical across conditions. None matched the strict one-word references, which often reject explanatory sentences. Abstaining correctly does not imply a correct answer.

| Answer quality on the same 96 skill prompts | Math | Python | JSON | Total |
| --- | ---: | ---: | ---: | ---: |
| Unmodified Qwen with task supplied | 4/48 | 14/24 | 0/24 | 18/96 (18.8%) |
| Previous packages with task supplied | 9/48 | 18/24 | 15/24 | 42/96 (43.8%) |
| Upgraded packages with task supplied | 22/48 | 18/24 | 15/24 | 55/96 (57.3%) |
| Previous packages with revised automatic selection | 8/48 | 16/24 | 15/24 | 39/96 (40.6%) |
| Upgraded packages with first automatic selection | 17/48 | 16/24 | 14/24 | 47/96 (49.0%) |
| Upgraded packages with revised automatic selection | 19/48 | 16/24 | 15/24 | 50/96 (52.1%) |
| First automatic selection and first checker | 31/48 | 16/24 | 14/24 | 61/96 (63.5%) |
| **Revised automatic selection and checker** | **35/48** | **16/24** | **15/24** | **66/96 (68.8%)** |

- **Model improvement.** Holding the explicit math label fixed, the new adapter gained 13 answers over v0.2. With the same automatic router it gained 11. Python and JSON weights were unchanged. All skill results use the existing strict graders. JSON must be directly parseable.
- **Cost of automatic selection.** Using the predicted route cost five correct answers compared with supplying the correct label to the upgraded model. This is separate from the eight misclassifications.
- **Exact verification.** The checker handled 25 of 48 math prompts. It got all 25 right, fixing 16 model errors without changing a correct answer to an incorrect one. For example, Qwen answered 4 for `52 - 3 * (7 + 8)`. The checker returned 7. The other 23 math prompts used the model alone. The 35/48 score belongs to the combined system.
- **Breakdown.** Automatic math improved from 8/12 to 9/12 for arithmetic, 4/12 to 9/12 for equations and 0/12 to 10/12 for multi-step expressions with verification. Word problems remained 7/12. Relative to the prior manually labelled system, the final system fixed 27 answers and lost three.
- **Limits.** These are small, independently authored English examples. The recognizer uses rules and can decline valid requests. The checker covers limited phrasing, affine equations in one variable and integer results. It cannot verify general mathematics. Python covers short numeric functions. JSON covers item and quantity extraction. The task mix differs from earlier experiments, so percentages across different tables do not measure a trend.

**Try it.** Launch [Skills.command](Skills.command) and enter a question without a menu choice. The selected package and reason appear above the answer. If a check is possible, the original model response and separate calculation both appear. Use [Routing.html](Routing.html) locally to filter every example by task, missed route, correction or final error. The replay includes synthetic data only.

**Checks on the Mac.** All 125 Python 3.11 tests passed with the local model and trained packages. Python 3.12 passed 115 offline checks and skipped 10 dependency or model tests. The live launcher ran math, Python, JSON, a general question and a manual override. Regrading the replay reproduced the report. A Node simulation verified 402 navigation states and 11 empty filter combinations. Chrome headless exited before producing a screenshot, so the layout has not been visually inspected.

**Next work.** Improve unassisted multi-step reasoning, handle more implicit requests and test against independently collected real prompts with permission. Keep measuring routing, unassisted answers and exact checks separately.

## How to maintain this document

Update the date, relevant checklist and phase row in the same change as the implementation. Link the command or test and the observed result. Keep failures visible. Append a dated entry for each experiment, including model revision, test counts, configuration and remaining limitations. Keep model files, raw training data and private paths out of Git.
