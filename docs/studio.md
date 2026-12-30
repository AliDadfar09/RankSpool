# RankSpool Studio and experiments

[Quickstart](../README.md) · [Release notes](../CHANGELOG.md) · [Roadmap](../PROGRESS.md)

Run commands from the project root. Use the source checkout for all launchers, training examples and recorded results.

## Open RankSpool Studio

To build the portable browser preview instead, run `python3 -m examples.preview` in the source checkout and open `dist/RankSpool-Studio.html`. Local models are optional. GitHub scans run only on request.

Double-click **Studio.command** in the checkout. It builds **RankSpool.app** alongside the launcher and opens it. The first build needs the macOS command line tools with Swift. The app uses a local WebKit window and a Python process connected by pipes. Keep the checkout in place. Run the launcher again after changing its path, Python environment or feed settings. The local build carries an ad hoc signature and is intended for this Mac.

| View | What to try |
| --- | --- |
| GitHub Radar | Browse 15 featured repositories offline. Select a topic to filter or edit the query and press **Scan GitHub** for current public metadata. Click a repository name, then **Inspect files**. |
| Adapter Finder | Choose **Examples** for a known match, or enter up to five GitHub projects. **Scan projects** reads public filenames. **Load cached** replays previous results offline. |
| Saved | Bookmark projects on this device. This does not star them on GitHub. |
| Playground | Inspect a route without loading a model. With the CPU setup, compare the base response and an automatic or selected adapter on the same prompt. The independent calculation appears above both outputs. **Calendar JSON · 4B MLX** compares original, three-example and trained responses. |
| Routing evaluation | [Try the six samples or paste up to 100 labelled prompts](evaluation.md). Review missed routes and unwanted activations by language without loading a model. |
| Packages | Choose a model folder. Install an available version, activate it and use **Try prompt**. Restore the previous selection or the base. Use **Run check** to exercise the local signed registry with a disposable test package. |
| Benchmarks | Review recorded tests, including the [second Qwen to Granite comparison](transfer_v2.md), or launch a native MLX run. Each run has a separate store, report and rollback check. |
| Roadmap | Expand each of the ten phases for its original estimate, evidence and open work. |

For a browser-only preview, open [index.html](../rankspool/ui/index.html) from a local checkout and keep its sibling files together. It includes four recorded Playground comparisons, the repository browser, charts and timeline. Local generation and adapter changes require Studio. For live CPU comparison, use the [unquantized Qwen3 0.6B snapshot and CPU dependencies](#run-the-cpu-demo). Choose **Packages → Prepare skills** to build an automatic plan if one is missing. The first run can take several minutes. For the [native 4B workflow](../examples/MLX.md), install the MLX extra and have the Qwen3 4B 4-bit snapshot available. Open **Benchmarks → Train and test** to train a separate calendar JSON adapter. Use **Playground → Calendar JSON · 4B MLX** for a custom request. The original and three-example prompts work before training, and the third result uses the latest completed Studio JSON run. No calendar is connected.

The two optional attachment checks use local packages from the [transfer experiment](transfer.md) and [4B composition experiment](../examples/MLX.md). The **Check composition** action verifies that MLX loaded the combined matrices, ran a forward pass and restored the original selection. It does not remeasure classification accuracy.

### Discover GitHub projects

```sh
python3 -m rankspool discover --offline
python3 -m rankspool discover 'topic:lora language:Python'
python3 -m rankspool discover 'mlx in:name,description language:Swift'
python3 -m rankspool discover 'mlx in:name,description language:Swift' --offline
python3 -m rankspool inspect-repo huggingface/peft
python3 -m rankspool inspect-repo huggingface/peft --offline
python3 -m rankspool mine mamounyosef/commit-message-llm huggingface/peft
python3 -m rankspool mine --offline mamounyosef/commit-message-llm huggingface/peft
python3 -m rankspool mine --query 'topic:lora language:Python'
```

A scan sends the query to [GitHub repository search](https://docs.github.com/en/search-github/searching-on-github/searching-for-repositories) without credentials. It requests up to 50 public, non-archived, non-fork repositories sorted by stars. The query and latest complete result are cached locally. Repeat the same search to see changes in stars for matching repositories. The browser preview retains its last complete search separately. A partial scan never replaces the last complete result.

In **GitHub Radar** or **Saved**, choose **Clear filters** to remove the text filter and selected topic together. The GitHub query, saved projects, layout and sort order stay the same. Clearing filters uses the current results without contacting GitHub.

**Check first 5** takes the first five visible results from Radar or Saved into Adapter Finder. Review the list and choose **Scan projects**. **Stop after current project** preserves completed inspections. **View JSON** selects the report for copying. The CLI accepts names or HTTPS GitHub project URLs. With no names, `mine` checks the first five results for the query. Use `--offline` to read the local cache. Check the report for errors, skipped projects and partial results.

The [first five public projects](../results/github-batch.json) in the 29 December test had 6,810 regular files and no matching layouts. For a positive result, choose **Examples** in Adapter Finder. These two recorded results work offline even on a fresh installation. The CLI needs a successful prior scan before it can replay that inspection with `--offline`.

**Inspect files** reads the latest public default-branch commit and its file tree. The result links to that specific version on GitHub. RankSpool groups filenames by directory, skips symlinks and submodules, and counts configuration-only folders separately. A full scan is cached locally for each repository. An incomplete tree, skipped unsafe paths or more than 100 candidate directories yields a partial result. A partial result leaves the previous cache intact.

| Reported layout | Evidence in one directory |
| --- | --- |
| RankSpool | `skill.json`, `adapter_config.json`, `adapters.safetensors` |
| MLX | `adapter_config.json`, `adapters.safetensors` |
| PEFT | `adapter_config.json` and either `adapter_model.safetensors` or `adapter_model.bin` |
| Unclassified | A recognized weights filename with missing configuration or mixed formats |

**Try a real example.** In Radar, search for `repo:mamounyosef/commit-message-llm`, open the result and choose **Inspect files**. On 29 December, the [pinned checkpoint folder](https://github.com/mamounyosef/commit-message-llm/tree/3aaa58d3c4fe2544212ad8a7fd53e875ff34ad5c/qwen2.5-coder-0.5b-qlora/checkpoint-6000) contained the PEFT filename pair. A second scan of `huggingface/peft` found 127 configuration-only directories. [Compare the recorded scans](../results/github-inspections.json). Live results can change as projects update.

A matching filename may point to an example, an empty file or a Git LFS reference. Inspection cannot establish compatibility, safety or quality. The package verifier and signed registry perform separate checks.

The [featured collection](../rankspool/ui/snapshot.js) uses rounded public counts observed on 29 December 2026 and short editorial descriptions. It excludes a radio networking project that shared the LoRa topic. The featured counts do not enter the growth calculation. Search and bookmark actions never download repository code, upload local prompts or install adapters. Inspect each project's license and compatibility separately.

### Build and test Studio

```sh
./Studio.command --build-only
codesign --verify --strict RankSpool.app
echo '{"action":"route","prompt":"Solve 3x + 7 = 31"}' | RankSpool.app/Contents/MacOS/RankSpool --smoke
node --test tests/*.test.cjs
```

The last command runs the interface logic tests with Node 20+. Follow the [source bundle guide](bundle.md) to build and verify a clean copy. The [release checklist](release.md) tracks outstanding distribution work.

## Start here

**Qwen is the AI. RankSpool manages the small files that change how Qwen answers.** Each skill learns a pair of small matrices inside the final layer. The original three packages each used 1,008 examples. The upgraded math package uses 2,048. The rest of Qwen stays fixed.

| What you want to do | Open on your Mac |
| --- | --- |
| Inspect all 128 automatic choices offline | [Routing.html](../Routing.html) compares the old and new packages and separates model answers from calculator corrections |
| Compare math, Python and JSON offline | [Compare.html](../Compare.html) lets you inspect recorded answers on any laptop |
| Try math, Python and JSON live | [Skills.command](../Skills.command) selects the task from your question and shows the result |
| Replay calendar and support without a model | [Learn.html](../Learn.html) replays 144 fictional cases with filters for fixed answers and new mistakes |
| Type a message and see five predictions | [Try.command](../Try.command) uses the local Qwen3 0.6B snapshot and the CPU dependencies below |
| Watch one skill train, install and roll back | [Demo.command](../Demo.command) runs the original calendar experiment in an isolated store |

Open the local files in Finder. GitHub shows the source code. The live demo needs the full checkout. The HTML walkthrough works alone and has no external dependencies.

## Try three skills

**To inspect the results on any laptop**, clone the repository. On macOS, the following command puts it alongside other repositories in Documents.

```sh
git clone --branch v0.1.0rc1 https://github.com/AliDadfar09/RankSpool.git "$HOME/Documents/GitHub/RankSpool"
```

If you already have a synced working copy somewhere else on the Mac, double-click [Clone.command](../Clone.command) there. It clones the committed main branch locally when it matches the last known GitHub revision and configures GitHub as the remote. Otherwise it clones from GitHub. It refuses an existing destination. Models, local runs and uncommitted edits stay in the original folder.

Open [Routing.html](../Routing.html) from your downloaded folder to inspect the automatic run. No model or server is needed. [Compare.html](../Compare.html) shows the earlier manual selection experiment. On GitHub, read the [score table and experiment notes](../PROGRESS.md#automatic-selection-on-a-second-blind-set). This experiment uses generated text. The calendar and support examples further down demonstrate the older three-choice classifier.

**For new questions**, run [Skills.command](../Skills.command) on a Mac with the [CPU environment and model](#run-the-cpu-demo). Type your question directly. RankSpool uses local rules for English and a limited set of [Arabic, French and Spanish requests](routing.md) to choose the task. It explains its choice and falls back to base Qwen3 on unclear requests. Use `/math`, `/python`, `/json` or `/base` before a question to override the choice. Enter Q to quit.

| Try this | What happens |
| --- | --- |
| Solve 3x + 7 = 31 | The math adapter answers. A separate exact checker can independently verify 8. |
| Write Python solve(x) for x times 3 plus 5. | Qwen writes a short function. Generated code is displayed as text. |
| Change my order from 8 mugs to 4. Return item and qty as JSON. | The JSON skill should return `{"item":"mugs","qty":4}`. No order is placed. |
| Explain how to learn Python. | General requests stay on the original model. |

You can inspect the route with just Python 3.11+ installed. These commands do not load a model.

```sh
python3 -m rankspool route 'Solve 3x + 7 = 31'
python3 -m rankspool route 'Write Python solve(x) for x times 3 plus 5.'
```

A fresh clone trains the three original packages, checks combinations, then trains and validates the math upgrade. Plan for several minutes on the first run. Later launches reuse local packages. Use `./Skills.command --manual` for the original labelled comparison. Local experiments leave the normal RankSpool store and LM Studio alone.

### Reproduce the comparison

The launcher prepares the packages and starts the live demo. The commands below also run the second blind benchmark and generate local replays. Use a fresh name to start a separate run. For command-line experiments, activate the CPU environment first and run from the project root.

```sh
export MODEL="$HOME/.lmstudio/models/lmstudio-community/Qwen3-0.6B-MLX-bf16"
export RUN="runs/my-trio"
python -m examples.train_skills --model "$MODEL" --output "$RUN-source"
python -m examples.calibrate --model "$MODEL" --run "$RUN-source" --output "$RUN"
python -m examples.measure_skills validate --model "$MODEL" --run "$RUN" --output "$RUN/eval"
python -m examples.measure_skills confirm --model "$MODEL" --run "$RUN" --output "$RUN/checked"
python -m examples.measure_skills test --model "$MODEL" --run "$RUN" --output "$RUN/checked"
python -m examples.compare_skills "$RUN/checked"
python -m examples.skills_replay --eval "$RUN/checked" --output "$RUN/Compare.html"
python -m examples.upgrade_math --model "$MODEL" --run "$RUN" --output "$RUN/auto"
python -m examples.measure_routing --model "$MODEL" --run "$RUN" --dataset replication --output "$RUN/routing"
python -m examples.route_replay "$RUN/routing" --output "$RUN/Routing.html"
RANKSPOOL_TRIO="$RUN" ./Skills.command
```

Validation measures 19 configurations on 174 prompts. For each skill, the engine protects 95% of any positive improvement over the original and rejects scores below the original. It permits up to two percentage points of loss on an unrelated control. If the full combination fails, the engine searches measured alternatives. If none qualify, it uses helpful individual packages by supplied task, or the original model. Unrecognized tasks default to the original model. A second set of 112 prompts can veto a proposed combination. It cannot select another blend. A fallback skill must improve on one validation set without losing ground on either. The follow-up test evaluates the eight on/off configurations, the first proposal and the checked plan on 216 fresh prompts. Even a passing plan can fail on new wording.

The automatic benchmark keeps generated logs in the chosen output folder. Its first 256 questions are available with `--dataset holdout`. They were used to improve the rules, so use the 128-question replication results when evaluating the revised implementation. All examples are synthetic and English-only. The checker declines requests beyond its grammar. Unchecked model outputs can be wrong.

The [first run](../results/three-skills/FirstRun.html) also evaluated the original proposal on 318 earlier prompts. To reproduce that comparison separately, run the test command with the output directory set to `"$RUN/eval"`. Each evaluation accepts one test run.

To rebuild a plan separately, use the saved validation file with its exact packages. The command refuses test reports and changed model or package files. It creates a new store and leaves the normal active selection alone.

```sh
python -m rankspool resolve "$RUN/checked/valid.json" --model "$MODEL" \
  --packages "$RUN/packages" --output "$RUN/another-plan"
RANKSPOOL_CHECK_MODEL="$MODEL" RANKSPOOL_CHECK_RUN="$RUN" python -m unittest discover -s tests -v
```

The model, learned weights and raw prediction logs stay local. [Aggregate evidence](../results/three-skills) includes the calibration, validation, decision and test counts. The optional model tests compare cached decoding with independent generation and restore the original behavior after activating each package.

## First calendar example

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
source .venv-cpu/bin/activate
python -m pip install -e '.[cpu]'
./Demo.command
```

The demo trains a small rank-4 update, packages it, activates it, reloads it in another process and verifies rollback. On 48 synthetic requests the original Qwen3 0.6B chose the right action 24 times, the three-example prompt 23 times, and the installed adapter 44 times. This compares just three possible next tokens. See [method and limits](../PROGRESS.md#experiment-log).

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

For scripts, run `python3 -m rankspool list --json` from the current source checkout. It returns an array sorted by package key, for example `[{"key": "calendar@0.1.0", "active": true}]`. An empty store returns `[]`. Plain `list` still marks active packages with a star.

- A package contains `skill.json`, `adapter_config.json` and `adapters.safetensors`. Only these three files are accepted. Native LoRA matrices must be paired and agree with the declared rank.
- The model identifier covers weights, tokenizer, configuration and recognized template files. Verification reads the weights each time. Moving an unchanged model directory preserves its identifier.
- Installation records a version without activating it. Install a new version under a new number, then activate it. Rollback selects the preceding version or the base model. Removal unregisters inactive versions and retains their cached files.
- Use trusted model and adapter sources. Checksums detect changes. They cannot prove the publisher's identity, the claimed training model or the quality of a package. Review training configuration for local paths before distribution.

## Native MLX experiment

For the automated preflight, smoke test, training and rollback comparison, see [MLX.command](../MLX.command) and its [instructions](../examples/MLX.md). Studio completed the automated path on Metal. The commands below show how to run the individual tools with MLX-LM defaults, which differ from the automated training settings. Use a compatible local 4-bit Qwen3 4B model in `MODEL`. The adapter here learns a complete JSON response, a separate task from the three-choice CPU demo.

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
rankspool pack adapters/calendar --model "$MODEL" --name calendar-manual --version 0.1.0 --output runs/calendar-manual
rankspool install runs/calendar-manual --model "$MODEL"
rankspool activate calendar-manual@0.1.0 --model "$MODEL"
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

The offline suite covers package integrity, version conflicts, runtime selection, rollback and deterministic dataset splits. Real model tests are opt-in. Set the two environment variables shown under [Reproduce the comparison](#reproduce-the-comparison) to include them.

[MLX-LM training guide](https://github.com/ml-explore/mlx-lm/blob/main/mlx_lm/LORA.md) · [LoRA paper](https://arxiv.org/abs/2106.09685)
