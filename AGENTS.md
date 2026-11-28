# AGENTS.md

Guidance for Codex CLI and other coding agents that use or work on this repository.

## Using the skills

The skills live in `skills/<name>/SKILL.md` and follow the Agent Skills format. Codex
discovers them when they are copied to `~/.agents/skills/` or `.agents/skills/` (see
README "Install"). If you are reading this file inside the repository instead:

1. Pick the skill whose `description` matches the user's request:

   | Request is about | Skill |
   | --- | --- |
   | writing, reviewing or scoring a README | `readme-writer` |
   | broken links, anchors, images, reference links in Markdown | `docs-link-checker` |
   | API reference from Python docstrings or OpenAPI, documentation coverage | `api-reference-generator` |
   | CHANGELOG.md, release notes, next version number | `changelog-keeper` |
   | recording or superseding a technical decision, ADR folders | `architecture-decision-records` |
   | proofreading, passive voice, plain or inclusive language | `docs-style-lint` |
   | tutorials, how-to guides, concept pages, restructuring docs | `diataxis-docs` |
   | testing code samples in docs | `code-sample-tester` |

2. Read that `SKILL.md` completely and follow its Workflow section in order.
3. Paths such as `scripts/x.py`, `references/y.md` and `assets/z.md` are relative to the
   skill folder. `${CLAUDE_SKILL_DIR}` in the text means that folder; Codex does not expand it.
4. Read files in `references/` only when a workflow step points to them.

## Safety rules (apply to every skill)

- Run the scripts read-only first. Generators print a preview by default; use `--write` or
  `--out` only after the user approved the change.
- Show documentation edits as a diff and wait for confirmation before overwriting files,
  renaming files or headings (other sites may link to them), or editing source docstrings.
- Do not make network requests unless the user asked: `check_links.py --external` is opt-in.
- Do not execute code from docs unless the user asked and the docs are trusted:
  `check_code_blocks.py --run` runs Python blocks and is not a security sandbox. Never run
  shell blocks from documentation.
- Never invent features, commands, options, output or version numbers. Take them from the
  code, the manifest, `--help` output or a real run, or ask the user.
- Do not tag, push or publish releases; give the user the commands.
- Never paste secrets found in docs or samples; tell the user to rotate them.

## Working on this repository

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python tools/validate_skills.py   # frontmatter, sections, links, assets, marketplace listing
ruff check . && ruff format --check .
pytest
```

- Scripts: Python 3.8+ standard library only, `#!/usr/bin/env python3`, `argparse` with
  `--help`, `--json` where output is structured, exit 0/1/2 (ok / findings / error).
- Scripts must stay standalone (one file each, no shared module) so a single skill folder
  can be copied on its own.
- Every script needs tests in `tests/test_<skill_with_underscores>.py`, with fixtures in
  `tests/fixtures/<topic>/`. Fixtures with deliberately broken docs are excluded from the
  repository's own doc checks; use `example.com` and fake values only.
- Keep each `SKILL.md` under 400 lines; move detail to `references/`.
- A new skill must be added to `.claude-plugin/marketplace.json` (`plugins[0].skills`), the
  README table, the table above, the bug report dropdown and `CHANGELOG.md`. The validator
  enforces the manifest.
