# RankSpool 0.1.0rc1 source bundle

Build from a checkout with Python 3.11 or newer. To reproduce the [public beta](https://github.com/AliDadfar09/RankSpool/releases/tag/v0.1.0rc1), use the exact tag `v0.1.0rc1`. Later commits on `main` include updated documentation and roadmap text. The tool works offline and reads the version from [pyproject.toml](../pyproject.toml). Rebuilding replaces the ZIP and checksum for that version in the ignored `dist/` folder. No step publishes or uploads anything.

```sh
python3.11 -m examples.bundle
cd dist
shasum -a 256 -c RankSpool-0.1.0rc1.zip.sha256
unzip -Z1 RankSpool-0.1.0rc1.zip
```

The [builder](../examples/bundle.py) includes only named source files, launchers, documentation, tests and recorded results. It uses their current contents, including local changes and named files awaiting a commit. New filenames require review and an explicit entry in `ALLOW`. Fixed timestamps, sorted paths, stored entries and normalized modes make identical source bytes reproducible.

The archive omits Git history, machine settings, virtual environments, training runs, weights, installed packages and the generated app. The builder stops if an expected file is absent, symlinked, binary, over 2 MiB or matches a pattern for a local home path or common credential. Pattern checks cannot identify every secret or private prompt. Review the contents before sharing. The ZIP is unencrypted and its SHA-256 checksum detects changes without authenticating the publisher. See [release readiness](release.md), the [MIT license](../LICENSE) and [third-party notes](third-party.md).

## Build the standalone browser preview

Run `python3 -m examples.preview` from the project root. The resulting `dist/RankSpool-Studio.html` contains the styles, scripts, featured projects and recorded examples. Open the file directly in a browser. The initial view works offline. Live GitHub requests require an explicit scan. Build the preview from the same revision as the ZIP.

## Test an independent copy

From the same `dist/` directory on macOS with the Apple command line tools installed, extract into a fresh directory and rebuild the app. The command-line smoke test uses an isolated local store.

```sh
scratch="$(mktemp -d)"
archive="$PWD/RankSpool-0.1.0rc1.zip"
unzip -q "$archive" -d "$scratch"
cd "$scratch/RankSpool"
python3.11 -m examples.bundle
cmp "$archive" dist/RankSpool-0.1.0rc1.zip
python3.11 -m unittest discover -s tests
node --test tests/*.test.cjs
RANKSPOOL_HOME="$scratch/store" ./Studio.command --build-only
codesign --verify --strict RankSpool.app
echo '{"action":"route","prompt":"Solve 3x + 7 = 31"}' | RankSpool.app/Contents/MacOS/RankSpool --smoke
```

Double-click `Studio.command` in the extracted folder to launch Studio. A Mac without the optional Python packages or local models can still open the recorded browser preview at [index.html](../rankspool/ui/index.html). Follow the [setup instructions](../README.md) to run live comparisons and the [MLX notes](../examples/MLX.md) for native training. Node is only needed for the interface tests.

## Check the Python wheel

Use the extracted checkout from the previous step. The Python wheel includes the core CLI, Studio resources and license. Keep the source ZIP for the Mac launchers, training examples, recorded experiment data and test suite. Building the wheel needs a recent setuptools package in the build environment or package cache.

```sh
python3.11 -m pip wheel --no-deps --wheel-dir "$scratch/wheels" .
python3.11 -m venv "$scratch/core"
"$scratch/core/bin/python" -m pip install --no-index "$scratch/wheels"/rankspool-*.whl
"$scratch/core/bin/python" -m pip check
cd "$scratch"
"$scratch/core/bin/rankspool" route 'Solve 3x + 7 = 31'
```
