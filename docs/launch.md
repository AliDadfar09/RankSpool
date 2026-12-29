# RankSpool v0.1.0rc1 launch notes

[Try Studio](https://alidadfar09.github.io/RankSpool/) · [Watch the launch film](https://alidadfar09.github.io/RankSpool/film/) · [Download the public beta](https://github.com/AliDadfar09/RankSpool/releases/tag/v0.1.0rc1)

The [signed-out release check](https://github.com/AliDadfar09/RankSpool/actions/runs/52462995544) passed. The starter issues are open. The outreach drafts below have not been posted. Keep private examples, local paths, credentials and model files out of public material.

## A short demonstration

The [README](../README.md) opens with a 24-second trailer. It compares two JSON responses, shows the calendar scores and checks rollback. Expand **Watch the full launch film** to play the walkthrough in GitHub.

The [48-second film](https://alidadfar09.github.io/RankSpool/film/) has four chapters and a text transcript. The [MP4 download](https://alidadfar09.github.io/RankSpool/film/RankSpool-Launch.mp4) plays at 1080p, as does the trailer. Turn on sound to hear the mouse click and the keys as the prompt appears. Both films work without sound.

| Start | What to look for |
| --- | --- |
| 00:00 | A copper spool and the question that drives the test |
| 00:09 | Filter GitHub Radar, queue five projects and inspect a separate recorded example in Adapter Finder |
| 00:19.5 | Compare two answers to a JSON request and find a routing mistake |
| 00:30 | Check the [recorded scores](../results/native_calendar.json) and verify that every original reply returned after rollback |

### Reproduce the walkthrough

1. Ask which adapter is active and how to undo the last change. From the checkout, run `python3 -m rankspool demo`. Follow a real installation, activation and rollback with synthetic tensors. No model download is needed.
2. Open [Studio in your browser](https://alidadfar09.github.io/RankSpool/) and choose **Benchmarks**. Compare the original, three-example prompt and trained adapter in the [Qwen3 4B calendar run](../examples/MLX.md#measured-results-on-29-december). The 48 synthetic requests yielded 38, 46 and 38 correct JSON objects respectively. All 48 original responses returned byte for byte after rollback.
3. Show a failure. In **Routing evaluation**, run the six examples. Line 5 asks about using JSON for tables but selects the extraction skill. Ask testers for a minimal synthetic example where the wrong adapter activates.

The calendar result covers one local MLX run on an M2 Max. The small offline demo checks package behavior. The [routing exercise](evaluation.md) checks selection. Each answers a different question.

## Four good first issues

Opened on 29 December with the `good first issue` label. Follow the issue links below for current status. All four can be tested without downloading model weights.

### 1. Add JSON output to the local package list

[View issue #1](https://github.com/AliDadfar09/RankSpool/issues/1)

Scripts currently have to parse the star marking an active package. Add an opt-in `list --json` mode in [CLI `parser` and `execute`](../rankspool/cli.py) using [`Store.installed`](../rankspool/store.py).

- [ ] Return a JSON array sorted by package key, with only a string `key` and Boolean `active` per entry. An empty store returns `[]`.
- [ ] Preserve existing text output. Use [lifecycle fixtures](../tests/test_store.py) to check the empty, activated and rolled-back states.

### 2. Jump straight to routing mistakes

[View issue #2](https://github.com/AliDadfar09/RankSpool/issues/2)

A 96-request run makes missed decisions hard to find. Add a **Misses only** toggle to [`results` in the evaluation screen](../rankspool/ui/evaluation.js).

- [ ] Filter rendered decisions in memory. Keep the original line numbers, full-batch totals and exact math scores unchanged.
- [ ] In [the evaluation tests](../tests/evaluation.test.cjs), verify the sample shows only line 5 when filtered, restores six rows on reset and never calls the router again. Cover the zero-miss case.

### 3. Clear a stale Radar filter in one click

[View issue #3](https://github.com/AliDadfar09/RankSpool/issues/3)

Combining a topic and a text filter can leave an empty grid. Add **Clear filters** to [`discover` and `results`](../rankspool/ui/studio.js) when a filter is active.

- [ ] Reset the text input and selected topic together in both Radar and Saved. Preserve the GitHub query, bookmarks, layout and sort order.
- [ ] Use [Studio tests](../tests/studio.test.cjs) to recover from an empty grid without a network request. Confirm **Check first 5** follows the restored list.

### 4. Explain why an offline registry fetch failed

[View issue #4](https://github.com/AliDadfar09/RankSpool/issues/4)

Readers can have an index cached while the package itself is missing. Add a troubleshooting table to [the registry guide](registry.md). Compare [`Client._index` and `Client.fetch`](../rankspool/registry.py) with the [registry tests](../tests/test_registry.py).

- [ ] Distinguish a missing index, a missing package and an unknown or withdrawn release. Quote the short messages printed by the CLI.
- [ ] Give a recovery step for each case using a trusted feed. Show how a reader verifies the cache offline with the original pinned key. Keep all existing verification and withdrawal checks intact.

## Outreach drafts

Use the [repository](https://github.com/AliDadfar09/RankSpool) as the primary link. Check each community’s current rules. Share one useful example at a time and disclose your connection to the project.

### Show HN

The [Hacker News guidelines](https://news.ycombinator.com/newsguidelines.html) call for human-written submissions and replies. Use this as a factual outline and write the post yourself. Follow the [Show HN instructions](https://news.ycombinator.com/showhn.html).

- **Title direction** — Start with `Show HN` and describe testing and rolling back local LoRA adapters on a Mac.
- **Opening** — Describe the actual experiment that made you question whether an adapter helped. Include the 46/48 prompt result and the 38/48 trained result.
- **Hands-on step** — Link directly to the repository and give the one-command offline demo. Explain which parts of the Mac workflow need MLX and local weights.
- **Discussion** — Ask how others decide whether an adapter deserves to stay active. Be available to discuss the evaluation set and its limitations.

### Reddit

For a community that permits project posts and drafted text, adapt this experiment summary. In communities that require personal writing, use your own account of the experiment and follow their posting rules.

**Did fine-tuning beat three examples on a local calendar task?**

> I maintain RankSpool, a local tool for testing LoRA adapters and undoing changes. I compared Qwen3 4B on 48 synthetic calendar requests on an M2 Max. The original model and a trained adapter each got 38 JSON objects right. The three-example prompt got 46. After rollback, every original reply matched byte for byte.
>
> This is one small task. I’m interested in what you check before keeping a fine-tune. Which unrelated prompts would you include to catch regressions?
>
> [Experiment and setup](https://github.com/AliDadfar09/RankSpool/blob/main/examples/MLX.md) · [Code](https://github.com/AliDadfar09/RankSpool)

### X

> Did the LoRA help? On 48 synthetic calendar requests, Qwen3 4B got 38 right with the adapter and 46 with three examples. RankSpool restored all 48 original replies after rollback. Try the offline package demo from source. https://github.com/AliDadfar09/RankSpool

### LinkedIn

> How do you decide when to undo a model update?
>
> I built RankSpool to compare local LoRA adapters, check that each package matches its base model and restore an earlier selection. In one MLX test, three examples in the prompt beat the trained adapter by eight correct answers on 48 synthetic calendar requests. Rolling back reproduced all 48 original replies.
>
> I’d like feedback from people managing multiple adapter versions. Try the offline demo in the [source checkout](https://github.com/AliDadfar09/RankSpool) and tell me where you would want more evidence before switching versions.

### Awesome lists

Check the [Awesome MLX contribution guide](https://github.com/raullenchai/awesome-mlx/blob/main/CONTRIBUTING.md) and existing submissions. Propose one entry under **Apps & Demos** if it fits. Use the issue form or a single pull request. For other lists, confirm their inclusion criteria separately.

> [RankSpool](https://github.com/AliDadfar09/RankSpool) — Test versioned MLX LoRA adapters on a Mac, compare generated answers and roll back to an earlier selection.

## Responding to feedback

These are suggested maintainer targets. No automated responses or posts are scheduled.

| When | Action |
| --- | --- |
| Launch day | Keep time free for replies. Prioritize broken installs, lost state and failed rollback. Direct sensitive reports to [private reporting](../SECURITY.md). |
| Within one working day | Acknowledge new issues, link duplicates and ask for the smallest missing detail. Give a next check-in date for unresolved reports. |
| Every few days | Review open reproductions and first contributions. Share a small tested fix or documentation improvement when ready. Include verification steps and any remaining limitation. |
| Weekly | Summarize shipped changes, blockers and the next experiment. Track time to first reply, independently reproduced runs, rollback failures and first-time contributions. |

A useful first reply names the affected revision, states what you reproduced and gives the next check. Close a fixed issue with the patch or release link and a way for the reporter to verify the result.
