# Reporting a security issue

Report suspected exposure of local data, unexpected execution, model or package verification failures, registry signature failures that allow an invalid release, or unintended writes outside a chosen folder privately.

## Contact

Use [GitHub’s private vulnerability report for AliDadfar09/RankSpool](https://github.com/AliDadfar09/RankSpool/security/advisories/new) if the repository owner has enabled private reporting. The [GitHub reporting guide](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately) explains how to find the form.

If the form is unavailable, ask [AliDadfar09](https://github.com/AliDadfar09) through an existing private channel for a reporting address. If you have no private channel, open a [contact request](https://github.com/AliDadfar09/RankSpool/issues/new) with only the words “Please provide a private security contact.” Keep all technical details, attachments and identifying information private until a channel is confirmed.

## What to include privately

- RankSpool version or commit, operating system, Python version and affected feature.
- Expected behavior, observed effect, affected data and the least set of conditions needed to reproduce it.
- A minimal example using made-up data, if available. Omit live secrets, signing keys, real prompts, private repository names, model files and full logs.

Please keep testing within systems and data you control. If an exposed credential is involved, revoke it through its issuer and tell the maintainer which type of credential was affected.

## Scope and follow-up

The initial review covers the current release candidate and the default branch. Include the revision if an older build is affected. Maintainers should acknowledge the report privately, agree on a disclosure plan with the reporter, test the fix and share affected versions, mitigation and credit when appropriate.

For an unexpected model answer, a false route or a missing GitHub match with no security impact, use a [regular bug report](https://github.com/AliDadfar09/RankSpool/issues/new?template=bug_report.yml) with synthetic input. See [registry trust and limits](docs/registry.md#trust-and-limits) for how offline copies and withdrawal work.
