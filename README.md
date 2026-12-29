# RankSpool

RankSpool helps developers test LoRA adapters on local language models, compare answers and roll back to a known version.

[**Try Studio in your browser**](https://alidadfar09.github.io/RankSpool/) · [**Watch the 48-second film**](https://alidadfar09.github.io/RankSpool/film/) · [**Download the public beta**](https://github.com/AliDadfar09/RankSpool/releases/tag/v0.1.0rc1)

![Terminal replay of the offline demo verifying a sample adapter, installing it, activating it and restoring the original model](docs/assets/rankspool-demo.svg)

[Studio guide](docs/studio.md) · [Experiments and roadmap](PROGRESS.md) · [Changelog](CHANGELOG.md) · [Contribute](CONTRIBUTING.md) · [MIT license](LICENSE)

## Try it in 60 seconds

You need Git and Python 3.11 or newer on macOS or Linux. The demo runs offline after cloning. No API key, model download or Python package installation is required.

```sh
git clone --depth 1 --branch v0.1.0rc1 https://github.com/AliDadfar09/RankSpool.git
cd RankSpool
python3 -m rankspool demo
```

Already extracted the source ZIP? Run the last command from the folder containing this README.

The demo checks a tiny synthetic adapter against a sample model fingerprint. It installs and activates the package in a temporary store, rolls back and verifies the original files. Look for **original model unchanged**. It runs no inference and leaves your normal store alone.

## Did the adapter help?

On one Qwen3 4B test, three examples in the prompt beat our trained adapter by eight correct answers. RankSpool caught that gap and checked that every original response came back after rollback.

| Qwen3 4B on an M2 Max | Exact calendar objects | Accuracy |
| --- | ---: | ---: |
| Original | 38 / 48 | 79.2% |
| Three examples | **46 / 48** | **95.8%** |
| Trained adapter | 38 / 48 | 79.2% |
| After rollback | 38 / 48 | 79.2% |

These were 48 synthetic calendar requests. [Review individual predictions](results/native_calendar.json) or [reproduce the Metal run](examples/MLX.md). A different [CPU experiment](docs/studio.md#run-the-cpu-demo) tested a three-way classifier and found a gain from training. The two tasks use different scoring rules.

## Pick your next step

| Goal | How to start |
| --- | --- |
| Explore Studio in your browser | Open the [live demo](https://alidadfar09.github.io/RankSpool/). For offline use, run `python3 -m examples.preview` and open `dist/RankSpool-Studio.html`. Try **Benchmarks** or **Adapter Finder → Examples**. |
| Run the Mac app | Double-click [Studio.command](Studio.command) with the Swift command line tools installed. See the [Mac setup](docs/studio.md#open-rankspool-studio) for optional local generation and training. |
| Try an existing MLX adapter | [Package, verify, install and roll back](docs/studio.md#manage-a-package) using the exact local base model. |
| Test routing on your own prompts | [Label up to 100 requests](docs/evaluation.md) and inspect missed routes and accidental activations. |
| Share a version with a team | [Run a signed registry](docs/registry.md) and pin the publisher key. |

## Find public adapters on GitHub

```sh
python3 -m rankspool discover --offline
python3 -m rankspool mine mamounyosef/commit-message-llm huggingface/peft
```

The first command loads a saved collection. The second makes live GitHub API requests. It groups filenames by folder and links matches to the inspected commit. Up to five projects can be checked at once. Add `--offline` after a successful scan to replay it. [See the recorded comparison](results/github-inspections.json).

A matching filename is a lead. Check the source, license and base model before using an adapter. The scanner downloads no weights and installs nothing. Studio’s browser preview replays recorded model answers. Live inference and training require [local snapshots and optional dependencies](docs/third-party.md).

## Project status

**0.1.0rc1** is a public beta. The downloads include source, a Python wheel and an offline browser demo. The native Mac app builds locally from source. The package manager keeps its own selection history and never changes LM Studio’s active model. See [release checks](docs/release.md) for verified platforms and outstanding work.

[Report a bug](https://github.com/AliDadfar09/RankSpool/issues/new) · [Report a security concern privately](SECURITY.md) · [Find a first issue](https://github.com/AliDadfar09/RankSpool/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22)
