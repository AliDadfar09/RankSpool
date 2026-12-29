# RankSpool public beta

**0.1.0rc1 · 29 December 2026** · [Launch Studio](https://alidadfar09.github.io/RankSpool/) · [Download the beta](https://github.com/AliDadfar09/RankSpool/releases/tag/v0.1.0rc1) · [Release timeline](../PROGRESS.md#release-timeline)

## Launch checklist

| Area | Delivered | Follow-up |
| --- | --- | --- |
| First impression | [README](../README.md) with two inline videos, live demo, terminal replay and three-command quickstart | Keep the replay and links in sync with the next release |
| First use | The offline demo runs in a disposable store. The standalone HTML has recorded examples. | Test setup with independent users on clean machines |
| Discovery | GitHub About includes a description, the demo address and nine topics | Check broken links with each release |
| Adoption | [MIT license](../LICENSE), wheel metadata and [third-party inventory](third-party.md) | Review rights again before distributing any model files |
| Contributions | [Contributor guide](../CONTRIBUTING.md), [private reporting instructions](../SECURITY.md), templates and [four starter issues](launch.md#four-good-first-issues) | Triage new issues and request reproducible examples without private prompts |
| Launch | Public repository, GitHub prerelease, Pages demo and launch film | [Outreach drafts](launch.md#outreach-drafts) are available. No social posts or list submissions have been made |
| Maintenance | [Changelog](../CHANGELOG.md), [rollback instructions](../CHANGELOG.md#limits-and-rollback) and [response targets](launch.md#responding-to-feedback) | Acknowledge reports within one working day where possible and publish small tested fixes |

Topics include `lora`, `mlx`, `apple-silicon`, `local-llm`, `fine-tuning`, `model-evaluation`, `python`, `macos` and `peft`.

## What was verified

- [PR #5](https://github.com/AliDadfar09/RankSpool/pull/5) merged to main at `e858b72`. The [Linux and macOS checks](https://github.com/AliDadfar09/RankSpool/actions/runs/52460127277) passed. All 225 distinct Python tests passed across the local model environment and hosted runners. All 27 interface tests passed. See the [test matrix](../PROGRESS.md#29-december--private-github-validation) for skips.
- The [release build](https://github.com/AliDadfar09/RankSpool/actions/runs/52461939282) rebuilt the source archive and portable preview from the tagged commit, tested the installed wheel and checked all three downloads after upload.
- The [signed-out test](https://github.com/AliDadfar09/RankSpool/actions/runs/52462995544) cloned the public tag, ran the README command, installed the wheel from the public release, checked the three software files and film against their digests and compared the deployed Studio page with the local build.
- [Studio in Chrome](https://github.com/AliDadfar09/RankSpool/actions/runs/52460189987) supplied the 11 interface captures used in the film. The hosted demo replays model outputs. Local inference requires a compatible model snapshot. Live repository inspection uses GitHub's public API.

## Verify your downloads

Download the ZIP, HTML, wheel and `SHA256SUMS.txt` from the [release](https://github.com/AliDadfar09/RankSpool/releases/tag/v0.1.0rc1) into the same folder. On macOS run `shasum -a 256 -c SHA256SUMS.txt`. On Linux run `sha256sum -c SHA256SUMS.txt`. The [launch film](https://alidadfar09.github.io/RankSpool/film/) is hosted separately from the software downloads. Checksums detect changes to file contents. Use a trusted source for the expected digests.

The [source builder](bundle.md) uses the current checkout. Use tag `v0.1.0rc1` for exact reproduction. The downloads preserve the candidate-era roadmap, while main and GitHub Pages include the launch update.

## Desktop installers

The current Mac app builds locally from source with an ad hoc signature. No standalone installer ships in this beta.

1. **Mac first.** Keep the Swift and WebKit interface. Bundle a relocatable Python worker and its dependencies. Keep model weights optional. Test offline startup, repository inspection, inference, rollback and upgrades under a fresh macOS account without developer tools. Sign, notarize and verify a DMG before distribution.
2. **Windows next.** Reuse the Studio interface and message format with a Windows host. Port file locking and resource checks, provide a compatible inference backend and test the installer, launch, upgrade and removal under a standard user account. Target a signed EXE or MSIX.

## Future releases

Review changes, history and logs for private information before publishing. Keep credentials, weights, local paths and private examples outside the bundle. Run the [CI workflow](../.github/workflows/ci.yml) and [bundle checks](bundle.md) from the intended revision. Verify the private contact route and repeat the signed-out test. If a build fails after publication, record the affected version and publish a correction under a new tag. Keep the original tag intact.
