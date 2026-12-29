# RankSpool

Test **LoRA adapters** on your local language model. Compare answers side by side and roll back without changing the original weights.

[**Try Studio in your browser ↗**](https://alidadfar09.github.io/RankSpool/) · [Run the 60-second demo](#try-it-in-60-seconds) · [Download the beta](https://github.com/AliDadfar09/RankSpool/releases/tag/v0.1.0rc1)

https://github.com/user-attachments/assets/bddefc67-de99-4b81-9311-a5696f0e3bef

<details>
<summary>Watch the full launch film · 48 seconds</summary>

https://github.com/user-attachments/assets/8a2de987-92e2-4bf1-a461-5c4d270ef3e1

Follow the cursor from GitHub Radar to the final rollback check. [Jump to a chapter or read the transcript](https://alidadfar09.github.io/RankSpool/film/).

</details>

## Try it in 60 seconds

**In your browser** → Open [Studio](https://alidadfar09.github.io/RankSpool/) and choose **Playground → JSON**. The recorded prompt changes an order from eight mugs to four. Look closely at the item name. One answer says `mug` and the other says `mugs`. Which would pass your test?

**On your machine** → Use Git and Python 3.11+ on macOS or Linux. The demo runs offline after cloning. You can skip the model download, API key and package installation.

```sh
git clone --depth 1 --branch v0.1.0rc1 https://github.com/AliDadfar09/RankSpool.git
cd RankSpool
python3 -m rankspool demo
```

Look for `original model unchanged`. RankSpool verifies a tiny sample adapter, activates it in a temporary store and rolls back. Your own packages stay untouched. If you already downloaded the source ZIP, just run the last command in the extracted folder.

<details>
<summary>See the expected terminal output</summary>

![The offline demo verifies the package, activates sample@1.0.0, rolls back to the base model and confirms the original is unchanged.](docs/assets/rankspool-demo.svg)

This checks the package lifecycle with synthetic tensors. To generate new answers, [set up a local model](docs/studio.md#run-the-cpu-demo).

</details>

## Did the adapter help?

**Three examples in the prompt beat our trained adapter by eight correct answers.** We asked Qwen3 4B to turn 48 synthetic calendar requests into JSON on an M2 Max. Here’s how often the entire object matched.

| Configuration | Exact matches | Accuracy |
| --- | ---: | ---: |
| Original model | 38 / 48 | 79.2% |
| Three examples in the prompt | **46 / 48** | **95.8%** |
| Trained adapter | 38 / 48 | 79.2% |
| After rollback | 38 / 48 | 79.2% |

Rollback reproduced **all 48 original replies** byte for byte, including the ten mistakes. [Inspect the answers](results/native_calendar.json) or [repeat the experiment](examples/MLX.md). Training helped on a [separate classification task](docs/studio.md#run-the-cpu-demo).

## Pick your next step

| I want to… | Start here |
| --- | --- |
| Explore without installing anything | Open [Studio](https://alidadfar09.github.io/RankSpool/) and choose **Benchmarks** or **Adapter Finder → Examples**. For an offline copy, run `python3 -m examples.preview` and open `dist/RankSpool-Studio.html`. |
| Run the Mac app | Double-click [Studio.command](Studio.command) with the Swift command line tools installed. See the [Mac setup](docs/studio.md#open-rankspool-studio) for optional local generation and training. |
| Try an existing MLX adapter | [Package, verify, install and roll back](docs/studio.md#manage-a-package) using the exact local base model. |
| Test routing on your own prompts | [Label up to 100 requests](docs/evaluation.md) and inspect missed routes and accidental activations. |
| Share a version with a team | [Run a signed registry](docs/registry.md) and pin the publisher key. |

## Find public adapters on GitHub

Start with a saved collection, then inspect two public repositories for adapter files.

```sh
python3 -m rankspool discover --offline
python3 -m rankspool mine mamounyosef/commit-message-llm huggingface/peft
```

The second command checks live GitHub filenames and links each match to the commit it inspected. Check up to five repositories at once. Add `--offline` to replay a successful scan or [browse a recorded comparison](results/github-inspections.json).

> [!TIP]
> A filename is a clue. Check the source, license and base model before using an adapter. The scanner leaves weights on GitHub and installs nothing.

## Project status

**0.1.0rc1 · Public beta** includes source, a Python wheel and an offline Studio preview. The browser replays recorded answers. [Live inference and training](docs/third-party.md) use your own local models. RankSpool keeps a separate selection history and leaves LM Studio’s active model alone.

[Studio guide](docs/studio.md) · [Roadmap](PROGRESS.md) · [Changelog](CHANGELOG.md) · [Release checks](docs/release.md) · [Contribute](CONTRIBUTING.md) · [MIT license](LICENSE)

[Report a bug](https://github.com/AliDadfar09/RankSpool/issues/new) · [Report a security concern privately](SECURITY.md) · [Find a first issue](https://github.com/AliDadfar09/RankSpool/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22)
