# GitHub release readiness

**0.1.0rc1 · 29 December 2026** · This is a private release candidate. Public visibility, announcements and distribution require a separate release decision.

## Checklist audit

| Area | What was missing | Candidate status and evidence |
| --- | --- | --- |
| First impression | Long setup instructions hid the main workflow | [README](../README.md) opens with a one-line purpose, an [offline terminal replay](assets/rankspool-demo.svg) and the three-command quickstart. [Full guide](studio.md) retains the training and packaging commands. |
| First success | Live examples required model snapshots | `python3 -m rankspool demo` uses sample tensors in a disposable store. The recorded browser preview builds with `python3 -m examples.preview`. |
| Discovery | About covered only packaging | Description and nine topics verified in GitHub. Add a website link only after a demo has a working public address. |
| Adoption | No project license or third-party inventory | [MIT](../LICENSE) in the source and wheel metadata. [Inventory](third-party.md) covers model fingerprints, dependencies, synthetic examples and public data. Weights and trained packages stay outside the release. |
| Contributions | No issue forms or first tasks | [Contribution guide](../CONTRIBUTING.md), [security policy](../SECURITY.md), issue forms, PR template and [four starter issues](launch.md#four-good-first-issues). Check [open issues](https://github.com/AliDadfar09/RankSpool/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) before creating more. |
| Launch | No short demonstration or channel plan | A 21-second silent clip replays the measured 4B comparison and the offline CLI. [Launch notes](launch.md) cover Show HN, Reddit, X, LinkedIn and a relevant list. Publish only after people can try the project. |
| Follow-up | No release history or triage plan | [Changelog](../CHANGELOG.md) records changes, limitations and rollback. [Maintainer targets](launch.md#responding-to-feedback) cover first replies and follow-up releases. |

The nine topics are `lora`, `mlx`, `apple-silicon`, `local-llm`, `fine-tuning`, `model-evaluation`, `python`, `macos` and `peft`.

## Hosted checks on 29 December

[Core checks on a6f68e5](https://github.com/AliDadfar09/RankSpool/actions/runs/52456401561) passed all three jobs. Both Linux runners passed the network loopback test. The local model run covered the optional cases that hosted CI skipped. All 225 distinct Python tests passed in at least one environment. The [four starter issues](https://github.com/AliDadfar09/RankSpool/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) were opened and labelled. The [candidate branch](https://github.com/AliDadfar09/RankSpool/tree/release/v0.1.0rc1) is separate from main.

## Verification and distribution

1. Review the [progress log](../PROGRESS.md) and [Actions runs](https://github.com/AliDadfar09/RankSpool/actions) for the exact candidate commit. The [read-only workflow](../.github/workflows/ci.yml) checks Linux on Python 3.11 and 3.14, rebuilds the archive, exercises the wheel outside the tree and builds the native bridge on macOS. It never publishes a release.
2. Build the [source ZIP, checksum and portable preview](bundle.md). Run `python3 -m examples.terminal_cast` to refresh the README replay if the CLI changes. Compare the archive with the reviewed tree. Omit all credentials, models, local logs and machine settings.
3. Before changing visibility, review the complete Git history, issues, branches, Actions output and contributor permissions. A local scan of six pre-candidate commits and 112 historical blobs found no common credential or local home-path patterns. Author addresses used GitHub no-reply. Pattern checks cannot guarantee the absence of sensitive content.
4. Verify the private reporting channel. Review model and data rights separately if adding any third-party material. Confirm that no private feed, key, test prompt or unpublished dataset has been added.
5. With approval for the final revision, merge the reviewed changes, create the matching GitHub prerelease and attach the exact tested source ZIP, checksum and preview. Keep the release branch available while the quickstart names it. Verify the clone command and asset links from a signed-out browser after going public.
6. If a release fails, mark it as affected and point users to the previous working revision. Publish a corrected version under a new tag. For an adapter regression follow the [rollback instructions](../CHANGELOG.md#limits-and-rollback).

The optional hosted registry, public demo hosting, outside user trials and ongoing transfer experiments are separate work. RankSpool can test packages locally without them.
