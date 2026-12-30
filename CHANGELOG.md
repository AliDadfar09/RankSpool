# Changelog

## Unreleased

### Package list, Studio filters and offline help

- Use `rankspool list --json` to read package keys and active flags in scripts. Thanks to [ziYou-cc](https://github.com/AliDadfar09/RankSpool/pull/6) for the implementation and tests.
- Choose **Misses only** in Routing evaluation to focus on routing mistakes while keeping full-batch scores.
- Use **Clear filters** in Radar and Saved to restore the current results without another GitHub request.
- Use the [registry troubleshooting table](docs/registry.md#troubleshoot-an-offline-fetch) to identify missing cache entries and check a release offline.

## 0.1.0rc1 · 29 December 2026 · Public beta

Open [Studio in your browser](https://alidadfar09.github.io/RankSpool/) or [download the first public beta](https://github.com/AliDadfar09/RankSpool/releases/tag/v0.1.0rc1). The package format is version 1. The command line needs Python 3.11+ on macOS or Linux. The native interface needs macOS and the Swift command line tools.

### Try it

Run `python3 -m rankspool demo` in the extracted folder. It creates its own temporary store, verifies a tiny sample, activates it and checks that rollback restores the original selection. It requires no model files or credentials.

### Included

- Install and switch versioned LoRA adapters, verify the exact base model, and restore an earlier selection.
- Compare original and adapted responses in Studio. Inspect routing decisions on up to 100 labelled requests.
- Inspect up to five public GitHub projects per batch, pin the inspected commit and replay cached results offline.
- Reproduce the [CPU and Metal experiments](PROGRESS.md) using your own model snapshots. Try a local [signed registry](docs/registry.md).
- Build a [versioned source ZIP](docs/bundle.md) with an explicit file list and a separate checksum.

### Limits and rollback

The demo tests package management with sample tensors. Inference requires optional dependencies and separately obtained weights. In the [4B calendar run](examples/MLX.md#measured-results-on-29-december), three examples in the prompt outscored the trained adapter. The [second transfer experiment](docs/transfer_v2.md) lost an answer on an unrelated support task. The multilingual router can still activate the wrong skill.

There is no hosted package registry or bundled model. The locally built app uses an ad hoc signature. The browser preview uses recorded model outputs. File discovery cannot establish an adapter's provenance or quality.

For an adapter regression, run `python3 -m rankspool rollback --model "$MODEL"` using the same store and check `current --model "$MODEL"`. For a software regression, close Studio and return to the previous checkout and Python environment. Keep a separate store for evaluation with `RANKSPOOL_HOME`. Preserve any existing store before changing versions. See [contributing](CONTRIBUTING.md) for bug reports and [security](SECURITY.md) for private reports.
