# Security Policy

## Supported versions

| Version | Supported |
| --- | --- |
| 0.1.x | yes |

## What counts as a vulnerability

These skills are run by AI agents on real repositories, so unsafe behaviour or guidance is
treated like a code vulnerability:

- A script that makes network requests without `--external`, or executes documentation
  code without `--run`, or executes shell blocks at all
- A way for crafted Markdown, docstrings, OpenAPI files or ADRs to make a script execute
  something, write outside the file or folder it was given, or hang indefinitely
- `check_code_blocks.py --run` leaking the caller's environment variables or working
  directory into executed samples
- A `SKILL.md` workflow that tells the agent to overwrite files, rename files, publish
  releases, run untrusted code or make network requests without asking the user first
- A script that prints secret values it finds in docs

A check that misses a problem (false negative) or reports a wrong finding is a normal bug:
please open an issue.

## Reporting

Please **do not** open a public issue. Use
[GitHub private vulnerability reporting](https://github.com/saizul/technical-docs-skills/security/advisories/new)
with the affected skill, version, impact and steps to reproduce. Remove private
documentation, hostnames and secrets from examples.

You will get an answer within 5 working days. Fixes are released as soon as possible and
credited in the changelog unless you prefer otherwise.
