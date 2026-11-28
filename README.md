# technical-docs-skills

[![CI](https://github.com/saizul/technical-docs-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/saizul/technical-docs-skills/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/saizul/technical-docs-skills?sort=semver)](https://github.com/saizul/technical-docs-skills/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Stars](https://img.shields.io/github/stars/saizul/technical-docs-skills?style=social)](https://github.com/saizul/technical-docs-skills/stargazers)

**Agent Skills that help Claude Code and Codex write and maintain developer documentation,
with tested offline scripts that check your docs instead of guessing.**

Eight skills cover the documentation work every project has. You get a README people can
use, links that do not 404 and API reference that matches the code. You also get a standard
changelog, decision records, clear and inclusive prose, pages organised by what readers
need, and code samples that still run. Each skill ships a standard-library-only Python script, so the
mechanical checks are exact and the agent spends its effort on the writing.

- **Deterministic checks.** Every script prints findings with file and line, as text or
  JSON, with CI-friendly exit codes.
- **Offline and safe by default.** Nothing touches the network unless you ask
  (`--external` for links). Nothing is executed unless you ask (`--run` for Python
  samples). Generators print a preview; files change only with `--write`.
- **Tested.** 110+ tests on realistic fixtures, run on Python 3.11-3.13 in CI. The repository
  checks its own docs with its own scripts.

## Contents

- [Skills](#skills)
- [Install](#install)
- [Usage examples](#usage-examples)
- [How skills work](#how-skills-work)
- [FAQ](#faq)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

## Skills

| Skill | What it does | Try asking |
| --- | --- | --- |
| [readme-writer](skills/readme-writer/SKILL.md) | Writes a README from facts in the repository and scores it 0-100 (pitch, install, usage, code languages, license, contributing, help, badges, TOC, headings, placeholders) | "Write a proper README for this repo" |
| [docs-link-checker](skills/docs-link-checker/SKILL.md) | Finds broken relative links, images and `#anchors` (GitHub slug rules), case mismatches, undefined/unused reference links; external URLs only with `--external` | "Check the docs folder for broken links" |
| [api-reference-generator](skills/api-reference-generator/SKILL.md) | Markdown reference from Python docstrings (via `ast`, never imported; Google and NumPy styles) or OpenAPI 3; reports undocumented functions, operations and parameters | "Generate API docs from our openapi.json and list what is undocumented" |
| [changelog-keeper](skills/changelog-keeper/SKILL.md) | Keep a Changelog 1.1.0 lint (order, SemVer, ISO dates, section types, links), next-version suggestion, `--release` that moves [Unreleased] and updates compare links | "Update the changelog for the 2.4.0 release" |
| [architecture-decision-records](skills/architecture-decision-records/SKILL.md) | Creates Nygard or MADR ADRs, supersedes old ones in both directions, builds the index table, lints numbering, status, dates and sections | "Write an ADR for moving sessions to Redis" |
| [docs-style-lint](skills/docs-style-lint/SKILL.md) | Markdown-aware prose lint: passive voice, long sentences, filler and wordy phrases, inclusive language, repeated words; inline directives and project terms | "Proofread docs/ for clarity and inclusive language" |
| [diataxis-docs](skills/diataxis-docs/SKILL.md) | Classifies pages as tutorial, how-to, reference or explanation, checks the structure each needs, flags mixed pages, prints templates | "Our docs are hard to follow - restructure them" |
| [code-sample-tester](skills/code-sample-tester/SKILL.md) | Syntax-checks fenced Python, pycon, shell, console, JSON and TOML blocks; flags risky shell; optionally runs Python blocks in an isolated subprocess | "Do the examples in our README still work?" |

## Install

### Claude Code: plugin marketplace (recommended)

```text
/plugin marketplace add saizul/technical-docs-skills
/plugin install technical-docs-skills@technical-docs-skills
```

Or from your shell:

```bash
claude plugin marketplace add saizul/technical-docs-skills
claude plugin install technical-docs-skills@technical-docs-skills
```

Plugin skills are namespaced, for example `/technical-docs-skills:docs-link-checker`. Claude
also picks them up automatically when your request matches a skill's description. Update
later with `/plugin marketplace update technical-docs-skills`.

### Claude Code: copy the skills

```bash
git clone https://github.com/saizul/technical-docs-skills.git
# all projects (personal skills)
mkdir -p ~/.claude/skills && cp -r technical-docs-skills/skills/* ~/.claude/skills/
# or just one project
mkdir -p .claude/skills && cp -r technical-docs-skills/skills/docs-link-checker .claude/skills/
```

Each release also has one zip per skill and an all-skills zip under
[Releases](https://github.com/saizul/technical-docs-skills/releases).

### Codex CLI

Codex reads skills from `~/.agents/skills` (all repositories) and `.agents/skills` in a
repository (from the current directory up to the repository root):

```bash
git clone https://github.com/saizul/technical-docs-skills.git
mkdir -p ~/.agents/skills && cp -r technical-docs-skills/skills/* ~/.agents/skills/
# or per repository
mkdir -p .agents/skills && cp -r technical-docs-skills/skills/changelog-keeper .agents/skills/
```

Codex also ships a `$skill-installer` skill that can install skills from a GitHub
repository; ask it to install from `saizul/technical-docs-skills`. Skill locations and the
installer are described in the [Codex skills documentation](https://developers.openai.com/codex/skills);
check it if your Codex version behaves differently. [AGENTS.md](AGENTS.md) explains how
Codex and other agents should use these skills.

### Any other agent

The skills follow the open [Agent Skills format](https://agentskills.io/specification):
a folder with `SKILL.md` (YAML frontmatter and instructions), `scripts/`, `references/` and
`assets/`. Point your agent at the folder, or run the scripts yourself; every script has `--help`.

## Usage examples

```text
> Check our docs before the release.
  (Runs check_links.py, style_lint.py and check_code_blocks.py: 3 anchors broken by a heading
   rename, a case mismatch that only fails on Linux, two snippets with outdated function
   names, "whitelist" in the config guide. Proposes one diff per file.)

> Cut the 2.0.0 release in the changelog.
  (changelog_lint.py --suggest-bump says major because of a Removed entry, --release 2.0.0
   previews the new section and compare links, writes it after you confirm.)

> We decided to move sessions from Postgres to Redis. Write it up.
  (adr.py new "Move sessions to Redis" --supersedes 4, fills Context, Decision and
   Consequences from the discussion, marks ADR 4 superseded, regenerates the index.)
```

Run the scripts directly too:

```bash
python3 skills/readme-writer/scripts/readme_score.py README.md --min-score 80
python3 skills/docs-link-checker/scripts/check_links.py README.md docs/
python3 skills/api-reference-generator/scripts/api_ref.py python src/mypkg --check
python3 skills/api-reference-generator/scripts/api_ref.py openapi openapi.json --out docs/reference/http-api.md
python3 skills/changelog-keeper/scripts/changelog_lint.py CHANGELOG.md --suggest-bump
python3 skills/architecture-decision-records/scripts/adr.py --dir docs/adr lint
python3 skills/docs-style-lint/scripts/style_lint.py docs/ --fail-on warning
python3 skills/diataxis-docs/scripts/diataxis_check.py docs/ --json
python3 skills/code-sample-tester/scripts/check_code_blocks.py README.md docs/ --strict
```

## How skills work

At startup the agent loads only each skill's `name` and `description` (about 100 tokens
each). When your request matches a description, it reads that skill's `SKILL.md`: the
workflow, decision points and safety rules. Longer material lives in `references/` and is
read only when a step needs it; `assets/` holds templates and example config. Scripts run as
normal commands, so their output is exact and repeatable.

```text
skills/<skill-name>/
  SKILL.md          frontmatter (name, description) + workflow
  scripts/          standalone Python 3 helpers (stdlib only, --help, --json)
  references/       style rules, checklists, format specs
  assets/           templates and example config
```

## FAQ

**Do the scripts need network access or extra packages?**
No. They use the Python 3.8+ standard library and work offline. The link checker requests
external URLs only with `--external`. The API generator reads YAML specs only when PyYAML
is already installed; JSON always works.

**Will the code sample tester run arbitrary code from my docs?**
Not by default: it only parses and syntax-checks. `--run` executes Python blocks (never
shell) in a subprocess with isolated mode, a temporary directory, a minimal environment and
a timeout. That limits accidents but is not a security sandbox, so use it on docs you trust,
ideally in CI or a container.

**Does this replace Vale, markdownlint, lychee or Sphinx?**
No. The scripts are small, dependency-free checks that an agent can run anywhere. If your
project already uses those tools, the skills' workflows still apply; keep your tools as the
CI gate.

**Which Markdown flavour?**
CommonMark and GitHub Flavored Markdown, with GitHub's anchor rules. Other site generators
(MkDocs, Docusaurus) mostly match; differences are listed in the link checker's reference.

**Can I use the checks in CI?**
Yes. Every script exits 1 on findings (configurable with `--fail-on` or `--min-score`) and
supports `--json`. This repository's own CI runs them on its docs.

## Roadmap

Ideas for new skills (good first contributions; see [CONTRIBUTING.md](CONTRIBUTING.md)):

- `docs-site-setup` - MkDocs Material or Docusaurus scaffold with navigation by Diataxis type
- `release-notes-writer` - user-facing release notes and upgrade guides from the changelog and merged pull requests
- `cli-reference-generator` - Markdown reference from `--help` output or argparse/click definitions
- `docs-screenshot-guide` - consistent screenshots: sizes, annotations, alt text, when to use text instead
- `docs-translation-prep` - extract strings, a glossary and translation-friendly writing checks
- `docs-freshness-audit` - pages not updated since the code they describe changed (git history)
- `glossary-builder` - collect terms, write definitions, link first uses
- `openapi-examples` - generate realistic request/response examples for every operation

## Contributing

Contributions are welcome: new checks, new skills, fixture docs that show false positives,
fixes and better docs. Read [CONTRIBUTING.md](CONTRIBUTING.md) for the skill template, the
quality bar and how to run the validator and tests:

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python tools/validate_skills.py && ruff check . && ruff format --check . && pytest
```

Please follow the [Code of Conduct](CODE_OF_CONDUCT.md) and report security issues privately
as described in [SECURITY.md](SECURITY.md). Questions and bugs go to
[Issues](https://github.com/saizul/technical-docs-skills/issues).

## License

[MIT](LICENSE) (c) Saizul Amin
