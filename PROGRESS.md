# RankSpool progress

**Updated 30 December 2026 · 0.1.0rc1 · Public beta**

[GitHub release checklist](docs/release.md) · [Quickstart](README.md#try-it-in-60-seconds) · [Changelog](CHANGELOG.md)

[Try Studio](https://alidadfar09.github.io/RankSpool/) or [download the public beta](https://github.com/AliDadfar09/RankSpool/releases/tag/v0.1.0rc1). A [clean runner without GitHub credentials](https://github.com/AliDadfar09/RankSpool/actions/runs/52462995544) cloned the tag, ran the offline demo, tested the wheel, checked the downloads and verified the live site. The [release timeline](#release-timeline) records the launch and the proposed desktop work.

RankSpool packages small learned changes to a local AI model. It tests whether those changes work together and switches packages without rewriting the original model.

**Discovery and evaluation** — [Adapter Finder](docs/studio.md#discover-github-projects) inspected 6,810 filenames across five live repositories and reproduced the results offline. [Routing evaluation](docs/evaluation.md) accepts up to 100 labelled requests per batch. A [second transfer experiment](docs/transfer_v2.md) scored 51/72 on fresh synthetic calendar requests. The [source bundle](docs/bundle.md) includes the app source, tests and recorded results.

**Native Mac verification complete for the two-day sprint.** The [4B MLX test](examples/MLX.md#measured-results-on-29-december) produced 46/48 correct calendar objects with three examples, compared with 38/48 on the original model and 38/48 with training. All 48 original responses returned after rollback. The Studio roadmap separates **3m 33s of measured work** from the original development estimates. The app also verified live GitHub discovery and a signed registry on this Mac.

**29 December** — [RankSpool Studio](Studio.command) adds GitHub discovery, a prompt comparison tool, local package management, benchmark charts and an interactive timeline. The [browser preview](rankspool/ui/index.html) also works with recorded examples. The [signed registry](docs/registry.md) supports local publication, retrieval, offline caching and withdrawal.

**New experiments** — Qwen3 4B improved from 43 to 68 correct classifications out of 96 on CPU. Across four languages, the router selected the correct task on 81/96 prompts. Generated answers scored 26/56 before arithmetic verification and 37/56 after it. The first cross-model transfer test reduced calendar accuracy. Both transfer experiments remain experimental. [Experiment details and remaining work](#29-december--studio-and-expanded-evaluation)

**Earlier English test** — RankSpool chose the correct route on **120 of 128** unseen questions (93.8%). Automatic selection answered **50 of 96** skill questions correctly with the model alone and **66 of 96** with exact math checks. The earlier manual system got 42 of those same 96 correct. The other 32 prompts tested when to leave the base model active.

[See the English comparison](#automatic-selection-on-a-second-blind-set) · [Replay the 128 questions](Routing.html) · [Try it live](Skills.command)

**Earlier three-skill result** — The checked plan answered **161/192** math, Python and JSON questions correctly (83.9%). The original model scored 54/192, enabling all three scored 151/192 and the first blend scored 146/192 on the same fresh questions. All 24 unrelated outputs matched the original. In this earlier run the application supplied the task label. Math was the weakest skill.

[Read the comparison](#three-skill-experiment) · [Open the offline replay after cloning](Compare.html) · [Try a question on your Mac](Skills.command) · [Run instructions](docs/studio.md#try-three-skills)

## Two-day sprint

The planned window ran from 28 to 30 December 2026, Dubai time. All Day 1 and Day 2 engineering checks passed by 29 December. The broader roadmap below records the separate release and research work.

### Day 1 · Make one package work locally

- [x] Check the name on GitHub and PyPI, create the private repository, and exclude local weights and run data.
- [x] Create an isolated Python 3.12 environment for the core. Identify the existing Python 3.11 CPU runtime.
- [x] Fingerprint the local Qwen3 0.6B BF16 and Qwen3 4B 4-bit snapshots.
- [x] Build the package manifest, validate native LoRA matrix pairs and check file digests.
- [x] Install, list, activate, inspect, roll back and unregister local packages.
- [x] Add machine-readable package status, show missed routes, reset repository filters and [document offline recovery](docs/registry.md#troubleshoot-an-offline-fetch).
- [x] Generate 144 training, 18 validation and 48 test requests using disjoint templates and event/day pairs.
- [x] Train a real adapter on CPU. Compare the original model, a three-example prompt and the installed adapter.
- [x] Reject the 0.6B package against the 4B model. Restore the base selection and reproduce the original candidate scores.
- [x] Pass all 21 offline tests with Python 3.12. Record measured scores and limitations.

### Day 2 · Test the limits

- [x] Confirm native MLX can see Metal. Load the installed 0.6B package and check that the expected layer receives both tensors. Record any conversion differences.
- [x] Train a separate QLoRA adapter for Qwen3 4B on the scheduled JSON task. Run a short memory and timing check before the full job.
- [x] Compare base, three-example prompt, adapter and rollback on all 48 cases. Record invalid JSON, field errors, exact matches, peak memory and runtime.
- [x] Score 36 unrelated arithmetic questions and 12 new handwritten calendar messages. Inspect all four missed cancellations from the original run.
- [x] Run the [Mac launcher](Demo.command) from a clean export of the tracked files. The installed adapter reproduced 44/48 and rollback restored 24/48.
- [x] Repeat the calendar CPU test in a fresh environment with newly installed dependencies. Python 3.12 reproduced 24, 23, 44 and 24 correct answers out of 48.
- [x] Train two Qwen3 4B CPU adapters and compare their combination. Reproduce the scores, measure memory and verify rollback. This is a separate three-choice classification task.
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
- [x] Add a four-language challenge with 40 fallback requests, and compare direct training with transfer to a second decoder family.
- [ ] Evaluate consented real requests from outside the project. The [local evaluator](docs/routing.md#evaluate-private-prompts-locally) is available.

**Exit test** — A second person can run one example, verify the package against a pinned local model, inspect the score changes and return to the baseline. The local tests reproduced these steps. Independent user testing remains open.

## Full roadmap

The time estimates are rough working ranges per phase. Some work can overlap. The research milestones are conditional on the experiments.

| Phase | Scope | Status | Original estimate | Evidence and remaining work |
| --- | --- | --- | --- | --- |
| 1 | Foundation and model identification | Done | 1–2 days | CLI, private history and fingerprints for Qwen3 and Granite snapshots |
| 2 | Package format and installation | Done for local v1 | 2–3 days | Integrity checks, version history, exact model matching and rollback |
| 3 | Training and inference | Verified locally | 3–5 days | 0.6B and 4B CPU runs, [native Metal attachment and 4B JSON training](examples/MLX.md#measured-results-on-29-december) |
| 4 | Benchmarking and regressions | Verified locally | 4–7 days | [CPU](results/calendar_json_cpu.json) and [MLX](results/native_calendar.json) each generated 192 replies and reproduced all 48 originals after rollback |
| 5 | Multiple adapters | Verified locally | 1–2 weeks | Two Qwen sizes tested. [MLX loaded the 4B combined update](results/native_attachments.json) without any tensor conversion or value changes |
| 6 | Conflict handling and routing | In progress | 2–4 weeks | [Four languages](docs/routing.md), overrides and fallback tested. [Local evaluation](docs/evaluation.md) is ready for independent users |
| 7 | Documentation and release | Public beta shipped | 4–7 days | [MIT](LICENSE), [beta downloads](https://github.com/AliDadfar09/RankSpool/releases/tag/v0.1.0rc1), [live demo](https://alidadfar09.github.io/RankSpool/), [CI](.github/workflows/ci.yml), [launch film](docs/launch.md#a-short-demonstration) and [four completed starter issues](#four-starter-issues) |
| 8 | Online package registry | Local implementation | 2–4 weeks | [Verified signed feed](docs/registry.md), downloads, uploads, cache and withdrawals. Loopback test passed in Studio. Public hosting pending |
| 9 | Desktop interface | Verified locally | 2–3 weeks | [Mac app](docs/studio.md#open-rankspool-studio) opened and restored its cache. Verified live batch inspection, routing evaluation, model comparison, folder picker and timing graph |
| 10 | Cross-model transfer | Two experiments complete | 3–12+ months | [Hard labels](docs/transfer.md) underperformed direct training. [Hybrid](docs/transfer_v2.md) gained two calendar answers over expanded direct training. General transfer is unresolved |

The Roadmap view in Studio shows these original ranges. The estimates describe the initial engineering effort. They are independent of elapsed time or launch dates.

## Release timeline

| Milestone | Status | Evidence or next decision |
| --- | --- | --- |
| 28 December · Foundation | Completed | Versioned adapter packages, composition, validation and rollback on CPU |
| 29 December · Mac app and discovery | Completed locally | Studio, live GitHub scan, signed loopback registry and [recorded GPU comparison](results/native_calendar.json) |
| 29 December · First-use experience | Completed locally | [Terminal replay](docs/assets/rankspool-demo.svg), isolated CLI demo, [browser preview builder](examples/preview.py) and [setup guide](docs/studio.md) |
| 29 December · Release preparation | Completed | MIT, nine GitHub topics, [four starter tasks](docs/launch.md#four-good-first-issues), dependency inventory and test matrix |
| 29 December · GitHub verification | Passed | [Linux 3.11 and 3.14, native Mac build](https://github.com/AliDadfar09/RankSpool/actions/runs/52456401561). [Four beginner issues](docs/launch.md#four-good-first-issues) opened and labelled |
| 29 December · Merge | Completed | [PR #5](https://github.com/AliDadfar09/RankSpool/pull/5) merged to main at `e858b72`. [All three checks](https://github.com/AliDadfar09/RankSpool/actions/runs/52460127277) passed |
| 29 December · Public beta | Live | [GitHub prerelease](https://github.com/AliDadfar09/RankSpool/releases/tag/v0.1.0rc1), [hosted Studio](https://alidadfar09.github.io/RankSpool/) and [verified downloads](https://github.com/AliDadfar09/RankSpool/actions/runs/52461939282) |
| 29 December · Launch film | Published | [48-second film](https://alidadfar09.github.io/RankSpool/film/) with Studio captures, cursor guidance and the recorded Qwen3 comparison |
| 29 December · README video | Published | Play the new 24-second trailer or expand the 48-second walkthrough in the [README](README.md). [Chapters, transcript and MP4](https://alidadfar09.github.io/RankSpool/film/) are on GitHub Pages. |
| 29 December · Picture and sound | Published | Both [README films](README.md) now play at 1080p. Rebuilt the close-ups, checked all ten transitions and matched the mouse clicks and typing to the screen. The [full film](https://alidadfar09.github.io/RankSpool/film/) also has a higher-bitrate download. |
| 30 December · First contributions | Complete on main | [PR #6](https://github.com/AliDadfar09/RankSpool/pull/6) and [issues #1–4](docs/launch.md#four-good-first-issues). Both filters are in the [live demo](https://alidadfar09.github.io/RankSpool/). The release downloads are unchanged. |
| After launch | Ongoing | Triage early reports within one working day and review the [feedback plan](docs/launch.md#responding-to-feedback) weekly |
| Next desktop update | Proposed | Package a self-contained Mac app. Verify installation, offline use and rollback on a clean Mac before distributing a signed and notarized DMG |
| Windows desktop | Proposed after Mac | Reuse Studio with a Windows host and a portable worker. Test a signed installer and uninstall on clean Windows systems |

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

**28 December · Qwen3 0.6B BF16 on an M2 Max** · [Run it](docs/studio.md#try-three-skills) · [Replay the first test](results/three-skills/FirstRun.html) · [Replay the follow-up](Compare.html) · [Aggregate results](results/three-skills)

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

### 29 December · Studio and expanded evaluation

**Local reproduction.** On an M2 Max, Python 3.11, PyTorch 2.14.0 and Transformers 5.17.0, the fresh three-skill run reproduced every package manifest and per-task test count in [the earlier 216-request report](results/three-skills/test.json). The new math package again won 119/192 validation cases at scale 1.0. A separate Python 3.12 environment installed the CPU extra from cached distributions, including PyTorch 2.8.0 and Transformers 5.27.1. The calendar experiment reproduced 44/48 and restored all baseline scores.

| Experiment | Results | Interpretation |
| --- | --- | --- |
| [4B CPU composition](results/quantized.json) | Base 43/96, calendar 59, support 51, combined 68, restored 43 | Combined fixed 34 and broke nine. Arithmetic stayed at 12/36. All 432 cached candidate scores were restored. |
| [Multilingual challenge](results/languages.json) | Earlier routes 51/96, new routes 81/96. With automatic selection, 26/56 correct answers from the model and 37/56 with checks | Two of 40 unrelated requests activated JSON. Exact arithmetic corrected 11 answers. The prompts are synthetic. |
| [Transfer](results/transfer.json) | Calendar base 24/48, direct training 26, distilled 20, distilled plus support 18, restored 24 | The teacher labelled 106/144 training examples correctly. Transferring its predictions to Granite's Llama text decoder cost six correct answers versus direct training. |

The 4B experiment expands one 4-bit block at a time on CPU. The first run finished scoring but failed while writing the summary. After the fix, a fresh run matched the regraded results in 101.6 seconds with 3.33 GiB peak resident memory. This does not measure free-form generation. MLX 0.32.5 and 0.33.0 both stopped at Metal initialization. The [native launcher](MLX.command) includes a two-step trial, training, per-field JSON scoring, time and memory measurement, and a rollback comparison for a GPU-enabled session.

**Studio.** The compiled Swift app passed local signature verification. Its Python bridge returned the model inventory, the 15-repository snapshot and four live Qwen3 comparisons. The [recorded outputs](rankspool/ui/recordings.js) include the model's incorrect answer of −1 to `52 - 3 * (7 + 8)` and the independent correction to 7. The new [desktop tests](tests/test_desktop.py) exercise an actual install, active and explicit comparisons, rollback and unregister in a temporary store. The first visual launch check was interrupted. The follow-up below verified the native window and folder picker.

**GitHub and registry.** The featured snapshot uses public GitHub search and individual repository pages. Direct GitHub DNS resolution was unavailable to the worker. We later tested live refresh inside the Mac app. Tests use controlled API responses to exercise filtering, star changes, cache recovery and failures. Registry tests cover signed publication, HTTP upload, download, withdrawal and offline cache checks using local files and socket pairs. A clean installed CLI also verified a trained package, activated it and restored the original model. The TCP listener test was skipped because the session denied loopback binding. No public service, release or repository visibility change was made.

**Initial verification.** Python 3.11 with the real model passed 172 of 173 tests, with only the TCP listener skipped. Standard Python 3.12 passed 157 tests with 16 skips. All four Node interface tests passed, including comparison of all five charts with their source reports. These tests simulate the DOM and cannot establish visual rendering. The CI workflow has not yet run on GitHub.

### 29 December · Native training, generation and live discovery

**Native package checks.** On this M2 Max, Python 3.11.16, MLX 0.32.2 and MLX-LM 0.31.3 ran through the Studio Benchmarks view. The [two CPU packages](results/native_attachments.json) attached at the expected final down projections. Four tensors across both packages matched exactly. Both forward passes produced finite outputs and both selections rolled back.

**4B calendar JSON.** The first 150-step run exposed MLX's use of JSON null for missing optional safetensors metadata. The package reader now accepts that representation and continues to reject malformed metadata. After checking the original export, we repeated the full trial, training, attachment and evaluation in a fresh directory. All 24 trained tensors matched. Both 4B runs below use the same model fingerprint, beginning with `96b9f3933eeb`, and the same 48 held-out requests. Their adapter training objectives differ.

| Runtime and adapter | Original | Three examples | Adapter | Restored | Measured duration |
| --- | ---: | ---: | ---: | ---: | ---: |
| [CPU, intent classifier](docs/calendar_json_cpu.md) | 40/48 | 46/48 | 23/48 | 40/48 | 308.30 s |
| [Metal, JSON generation](examples/MLX.md#measured-results-on-29-december) | 38/48 | 46/48 | 38/48 | 38/48 | 212.98 s across measured stages |

Every response had valid JSON and the expected keys. The CPU intent classifier changed all 16 moves to additions. The MLX JSON adapter gained one cancellation and lost one. Three examples gave the best result on each runtime. Further work should use new examples before changing that recommendation. The [native report](results/native_calendar.json) includes the model and package digests, raw synthetic predictions, peak allocations, field scores and elapsed times. The two runs use different timing and memory accounting.

**Studio acceptance.** Confirmed a 50-repository live search, a +1 star change on repeat search and cache restoration after relaunch. File inspection pinned [huggingface/peft at ffbece50](https://github.com/huggingface/peft/tree/ffbece50fa9bb146853a28e92e5cc4cb9f4a31af). The first scan hit the candidate cap because configuration-only folders were counted. The corrected inspection read 1,078 regular filenames, set aside 127 configuration-only folders, found zero recognized adapter weight files and reproduced that result offline. A second live inspection of [a public Qwen adapter project](https://github.com/mamounyosef/commit-message-llm/tree/3aaa58d3c4fe2544212ad8a7fd53e875ff34ad5c/qwen2.5-coder-0.5b-qlora/checkpoint-6000) found a PEFT configuration and weights filename together in one checkpoint folder among 50 regular files. [Both inspection results](results/github-inspections.json) contain only public metadata. The weights were neither fetched nor evaluated.

**Playground and roadmap.** The 0.6B comparison showed 31 and −1 on the equation `3x + 7 = 31`, with the independent calculation returning 8. The 4B Playground produced the correct Friday workout move at 18:00 under all three conditions. The folder picker opened and cancellation preserved the selected model. The Roadmap displayed the ten phases and separately measured stages.

**Verification.** The model-enabled suite ran 205 tests, with 204 passes and one skipped TCP bind in the restricted shell. Studio's isolated real loopback check separately passed signed upload, verified download, offline retrieval, withdrawal and rejection. All 17 JavaScript tests passed. A new wheel installed into a clean environment, passed dependency checks, loaded the offline collection and built a signed Mac app whose bridge solved the test equation. At this checkpoint the repository was private, before the hosted tests and launch recorded below.

### 29 December · Batch discovery, independent evaluation and private build

**GitHub mining.** Adapter Finder took the top five visible projects from the live Radar search. The [cached replay](results/github-batch.json) matched all five complete inspections. The 6,810 files included 127 folders with only configuration files and no matching adapter layout. A separate [two-project example](results/github-inspections.json) found one PEFT layout in 1,128 filenames. A layout is a lead for further inspection. These checks used public paths and metadata only.

**Routing.** The live six-request sample in [Routing evaluation](docs/evaluation.md) selected five routes correctly. It activated JSON on an explanatory question, one of two questions that should have stayed on the base model. The larger recorded set still scores 81/96 with two false activations among 40 base requests. The panel can now measure independent requests locally. No independent user trial has taken place.

**Transfer.** The [second Qwen3 0.6B to Granite Docling 258M trial](docs/transfer_v2.md) classified 51/72 new synthetic calendar requests correctly, compared with 28 original, 35 with hard teacher labels and 49 with expanded direct training. On unrelated support requests the hybrid scored 13/24 against 14/24 original and 15/24 expanded direct. Restoring the original reproduced all 540 action scores. The two CPU runs took 37.43 and 38.80 seconds and agreed on every prediction. The hybrid remains outside automatic selection.

**Local verification.** Of 215 model-enabled Python tests, 214 passed. The shell denied one local TCP bind, covered separately by the successful Studio registry check above. All 27 JavaScript tests passed. The [private source ZIP](docs/bundle.md) excludes the app binary, weights, run directories and Git history. A fresh extraction rebuilt the same 154-file ZIP byte for byte and passed 195 Python tests with 20 skips in the core environment. The rebuilt app passed local signature verification and returned 8 for `3x + 7 = 31`. Build and checksum checks are included in the [workflow](.github/workflows/ci.yml) without uploading the archive. At this point GitHub checks, release review, public hosting and independent testing were still open.

### 29 December · Source release candidate 0.1.0rc1

A fresh Qwen3 0.6B CPU run reproduced 24/48 for the original calendar classifier, 23/48 with examples, 44/48 with its adapter and 24/48 after rollback. The original scores returned exactly. The 4B Metal report was regraded from 192 recorded replies. The restricted shell did not expose Metal for a new training run. The earlier native Studio result remains the measured GPU run.

The model-enabled Python suite ran 225 tests in 90.56 seconds. All 224 runnable tests passed. The restricted shell skipped one TCP listener test. The separate Studio registry check and the socket-pair test cover that workflow. All 27 interface tests passed. The [demo](rankspool/demo.py) now fails if the original selection or model identity changes during rollback. Both CLI inference and the MLX experiment reject snapshots that request custom model or tokenizer modules.

The [release checklist](docs/release.md) records publication prerequisites. The [source builder](examples/bundle.py) includes 170 named files. The initial 21-second clip used the measured calendar scores and isolated CLI demo. The [launch film](docs/launch.md#a-short-demonstration) supersedes that cut. No independent user trial is claimed.

### 29 December · Private GitHub validation

[Actions run 52456401561](https://github.com/AliDadfar09/RankSpool/actions/runs/52456401561) passed on the release branch. The original main branch was left unchanged. The new description and nine topics were verified in GitHub. Each of [issues #1](https://github.com/AliDadfar09/RankSpool/issues/1), [#2](https://github.com/AliDadfar09/RankSpool/issues/2), [#3](https://github.com/AliDadfar09/RankSpool/issues/3) and [#4](https://github.com/AliDadfar09/RankSpool/issues/4) has the `good first issue` label.

| Environment | Observed result |
| --- | --- |
| Mac with local CPU models, Python 3.11 | 224 Python passes, one loopback skip, 27 interface passes |
| Linux, Python 3.11 and 3.14 | Each passed 206 Python tests including the network check and all 27 interface tests. Each skipped 19 optional model checks |
| Hosted macOS, Python 3.12 | Clean source extraction, signature verification and a native equation returning 8 succeeded |
| Local clean copies, Python 3.12 and 3.15 | Each passed 205 Python tests with 20 optional or sandbox skips. The source ZIP, terminal replay and portable preview were byte-identical on rebuild |

These runs overlap. All 225 distinct Python tests passed in at least one environment, as did all 27 interface tests.

### 29 December · Public beta on GitHub

The [release branch](https://github.com/AliDadfar09/RankSpool/pull/5) merged into main. The public tag `v0.1.0rc1` points to [e858b72](https://github.com/AliDadfar09/RankSpool/commit/e858b721b53c9ac860599915135f1ef560a824a7). The release build installed the wheel, exercised the CLI and downloaded the ZIP, wheel and offline preview again to verify their checksums. The tagged downloads preserve the pre-launch roadmap. The live demo and main now record the public launch.

[Chrome checks](https://github.com/AliDadfar09/RankSpool/actions/runs/52460189987) captured 11 Studio views. On the hosted site, Adapter Finder showed 1,128 filenames across two example projects. Benchmarks showed 38, 46, 38 and 38 correct calendar objects out of 48 for the original, three examples, adapter and rollback. These are recorded results. Local generation requires model files.

The [public access check](https://github.com/AliDadfar09/RankSpool/actions/runs/52462995544) verified the exact tag, software downloads, film digest and live HTML without credentials. External user trials, social outreach and the public registry remain open. The [desktop plan](docs/release.md#desktop-installers) covers the Mac and Windows work.

### Four starter issues

**30 December 2026.** [PR #6](https://github.com/AliDadfar09/RankSpool/pull/6) added `rankspool list --json` for [#1](https://github.com/AliDadfar09/RankSpool/issues/1). Verified empty, activated and rolled-back stores, sorted keys and unchanged plain text.

- [#2](https://github.com/AliDadfar09/RankSpool/issues/2) · **Misses only** isolates line 5 of the six examples. The score stays at 5/6. Restoring the list makes no additional router calls. Tests include the 96-request challenge and a batch with no missed routes.
- [#3](https://github.com/AliDadfar09/RankSpool/issues/3) · **Clear filters** resets the topic and text in Radar and Saved. In the [deployed preview](https://github.com/AliDadfar09/RankSpool/actions/runs/52718325001), verified 15 restored projects, the five-project Finder handoff and four temporary bookmarks. Checked keyboard focus and navigation at 390 and 1,728 pixels. Fixed overlapping mobile navigation labels.
- [#4](https://github.com/AliDadfar09/RankSpool/issues/4) · Reproduced three distinct CLI errors with a signed temporary feed. Verified the [offline recovery commands](docs/registry.md#troubleshoot-an-offline-fetch) with the same pinned key and checked that a refreshed withdrawal blocks a cached package.

**Public source checks.** With the Qwen3 0.6B CPU model and an isolated copy of the existing adapter run, 227 Python tests passed. The sandbox prevented the loopback test from binding a port. All 32 JavaScript tests passed. Rebuilt the 170-file archive and standalone preview from a clean extraction, verified the Mac app signature and checked that the bridge returned 8 for `3x + 7 = 31`. The changes are available on `main`. The `v0.1.0rc1` tag and assets are unchanged.

## How to maintain this document

Update the date, relevant checklist and phase row in the same change as the implementation. Link the command or test and the observed result. Keep failures visible. Append a dated entry for each experiment, including model revision, test counts, configuration and remaining limitations. Keep model files, raw training data and private paths out of Git.
