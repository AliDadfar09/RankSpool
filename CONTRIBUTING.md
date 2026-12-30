# Contributing to RankSpool

You can help check an adapter workflow without owning a model. Try a local replay, report a reproducible problem, improve an example or use a [completed starter task](docs/launch.md#four-good-first-issues) as an example for your first patch. Check [existing issues](https://github.com/AliDadfar09/RankSpool/issues) for related work before starting.

## Reproduce the basics

Use a checkout on macOS or Linux with Python 3.11 or newer. Node 20+ runs the interface tests. The signed registry tests use OpenSSH with `ssh-keygen -Y` support. The core checks need no model weights or cloud credentials.

```sh
python3 -m venv .venv
source .venv/bin/activate
export RANKSPOOL_HOME="$(mktemp -d)"
python3 -m rankspool demo
python3 -m rankspool route 'Solve 3x + 7 = 31'
python3 -m rankspool discover --offline
python3 -m unittest discover -s tests
node --test tests/*.test.cjs
```

The demo exercises installation, activation and rollback using test tensors. The routing command should select `math`. The offline search returns the bundled repository snapshot in this empty store. Some tests skip when optional dependencies, model paths or loopback networking are unavailable. Include those skips when reporting results.

Open [the browser preview](rankspool/ui/index.html) locally with the surrounding files intact. On a Mac with the Swift command line tools, run `./Studio.command` and try **Routing evaluation → Load sample → Run evaluation**. See [the Studio guide](docs/studio.md), [evaluation instructions](docs/evaluation.md) and the [MLX setup](examples/MLX.md) for additional checks.

## Choose a focused change

| Area | Start here | Check |
| --- | --- | --- |
| Version selection and rollback | [Store](rankspool/store.py) | [Lifecycle tests](tests/test_store.py) |
| Package compatibility | [Verifier](rankspool/package.py) | [Synthetic package tests](tests/test_package.py) |
| Public file inspection | [Python](rankspool/inspection.py) and [browser](rankspool/ui/inspect.js) | [Python fixtures](tests/test_inspection.py) and [browser fixtures](tests/inspect.test.cjs) |
| Routing | [Rules](rankspool/routing.py) and [evaluation screen](rankspool/ui/evaluation.js) | [Development cases](tests/test_language_routes.py) and [evaluation tests](tests/evaluation.test.cjs) |

Use synthetic fixtures and temporary stores. Keep network tests offline by substituting fixture responses. When adding a source file that belongs in the distribution, review the [archive allowlist](examples/bundle.py) and [bundle tests](tests/test_bundle.py).

## Report a problem or open a pull request

- For a bug, give the revision, system, shortest reproduction and expected result. Replace personal prompts and local paths with synthetic examples. Send suspected vulnerabilities through [private reporting](SECURITY.md).
- Include one change and its tests per pull request. Explain any change to model selection, saved state or rollback. Include a cropped screenshot for a visible change if practical.
- For benchmark work, name the model revision, hardware, dataset, baseline, failures and rollback outcome. Keep the original test set fixed. Use new development examples to change routing rules. Report model answers and independent calculations separately.
- Review `git diff --check` and `git status --short`. Leave keys, logs, local configuration, prompt histories, model weights and generated app bundles out of the patch. Include only material you have permission to contribute.

The [launch notes](docs/launch.md#responding-to-feedback) describe the proposed issue review schedule. Security fixes follow the [security policy](SECURITY.md).
