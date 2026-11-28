# Contributing to technical-docs-skills

Thank you for helping! New checks, new skills, fixes, fixture docs that expose false
positives and clearer instructions are all welcome.

- [Ways to contribute](#ways-to-contribute)
- [Good first issues](#good-first-issues)
- [Development setup](#development-setup)
- [Repository layout](#repository-layout)
- [Write a new skill](#write-a-new-skill)
- [Quality bar](#quality-bar)
- [Pull request process](#pull-request-process)

## Ways to contribute

| Size | Idea |
| --- | --- |
| 10 minutes | Fix a typo, clarify a workflow step, add a term to the style rules |
| 30 minutes | Add a fixture that triggers a false positive or a missed finding |
| 1-2 hours | Add a check or option to an existing script (see below) |
| Half a day | Write a new skill from the template |

Comment on an issue before you start so nobody else picks the same one.

## Good first issues

Each of these is self-contained and touches one script and its test file.

1. **docs-link-checker: `--baseline` file.** Accept a JSON file of known broken links and
   report only new ones, for gradual adoption in large docs folders.
2. **docs-link-checker: MkDocs and Docusaurus anchors.** Support `{#custom-id}` heading
   attributes and an `--anchors mkdocs` mode with that generator's slug rules.
3. **readme-writer: broken badge detection.** Flag badge images whose link and image point
   to different repositories (a common copy-paste mistake).
4. **changelog-keeper: `--from-git`.** Print draft entries grouped by Conventional Commit
   type from `git log` output read on stdin (no git calls inside the script).
5. **architecture-decision-records: `adr.py list --status accepted`.** Filter the index by
   status and output Markdown or JSON.
6. **docs-style-lint: headings in sentence case.** Optional rule that reports Title Case
   headings, with an allowlist for product names.
7. **docs-style-lint: `--fix` for safe terms.** Rewrite unambiguous replacements
   (`in order to` -> `to`, `e.g.` -> `for example`) and print a diff; never write by default.
8. **diataxis-docs: navigation report.** Read `mkdocs.yml` `nav:` and report pages that sit
   in a section of a different Diataxis type.
9. **code-sample-tester: JavaScript.** Check `js`/`javascript` blocks with `node --check`
   when Node.js is on PATH, skip with a clear message otherwise.
10. **code-sample-tester: YAML.** Parse `yaml` blocks when PyYAML is installed; report
    "skipped" otherwise.
11. **api-reference-generator: dataclass fields.** Render `@dataclass` fields with types
    and defaults as an attributes table.
12. **New skill: `cli-reference-generator`** (see the roadmap in the README).

## Development setup

```bash
git clone https://github.com/saizul/technical-docs-skills.git
cd technical-docs-skills
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt

python tools/validate_skills.py   # SKILL.md frontmatter, sections, links, assets, marketplace listing
ruff check . && ruff format --check .
pytest
```

To try your changes in Claude Code, either copy a skill to `~/.claude/skills/` or add your
checkout as a local marketplace:

```bash
claude plugin marketplace add ./technical-docs-skills
claude plugin install technical-docs-skills@technical-docs-skills
```

For Codex, copy the skill folder to `~/.agents/skills/`.

## Repository layout

```text
.claude-plugin/
  marketplace.json      marketplace + plugin entry listing every skill
  plugin.json           plugin manifest (name, version, author)
skills/<name>/
  SKILL.md              frontmatter + workflow (the part agents read)
  scripts/*.py          standalone helpers, Python 3.8+ stdlib only
  references/*.md       detail loaded on demand
  assets/               templates and example config
templates/skill/        copy this to start a new skill
tests/
  test_<skill>.py       one test module per skill
  fixtures/<topic>/     Markdown, Python and OpenAPI inputs (good and deliberately bad)
tools/validate_skills.py
```

## Write a new skill

1. Open a "New skill proposal" issue first so we can agree on scope.
2. Copy the template:
   ```bash
   cp -r templates/skill skills/my-docs-skill
   mv skills/my-docs-skill/scripts/your_script.py skills/my-docs-skill/scripts/my_check.py
   ```
3. Edit `SKILL.md`:
   - `name` equals the folder name: lowercase letters, digits, single hyphens, max 64 chars.
   - `description` (max 1024 chars) says **what** it does with concrete keywords and **when**
     to use it, starting the second part with "Use when ...". This text decides whether
     the agent picks the skill, so list the phrases users actually type.
   - Required sections: `## When to use`, `## When not to use`, `## Workflow`, `## Output`.
   - Workflow steps are imperative and numbered, with exact commands, decision points and
     the point where the agent must ask before changing anything.
   - Keep it under 400 lines; move tables, rules and long templates to `references/`.
4. Write the script: `argparse` with a useful `--help`, `--json` output and exit codes
   0 (ok) / 1 (findings) / 2 (error). Keep it read-only by default (`--write` to change
   files), with no network unless the skill's purpose needs it and the user opts in. Skip fenced code
   blocks when parsing prose; copy the small fence-tracking loop from an existing script.
5. Add `tests/test_my_docs_skill.py` with fixtures in `tests/fixtures/<topic>/`. Cover a
   bad input, a clean input with no findings, edge cases and the CLI exit codes.
6. Add the skill to `.claude-plugin/marketplace.json` (`plugins[0].skills`), the README
   skills table, the table in `AGENTS.md`, the bug report dropdown and `CHANGELOG.md`
   under "Unreleased".
7. Run the validator, ruff and pytest.

## Quality bar

- **Grounded in real practice.** Rules should come from a published standard or style
  guide (Keep a Changelog, SemVer, Diataxis, Google and Microsoft style guides, MADR) or
  from real docs. Link the source in the skill's references.
- **Safety first.** A skill must never tell the agent to overwrite docs, rename files,
  publish, execute untrusted code or call the network without showing the change and
  getting confirmation.
- **Deterministic where it matters.** If a step is "find every X in these files", write a
  script and test it instead of relying on the model reading 200 pages.
- **Low false positives.** If a check is often wrong, make it a suggestion/info or drop it,
  and document known false positives in the skill's references.
- **Fake data only.** Fixtures use `example.com` and invented projects.

## Pull request process

1. Fork, create a branch, make focused commits.
2. Make sure CI passes locally (validator, ruff, pytest).
3. Fill in the pull request template.
4. A maintainer reviews within a few days. Small, focused pull requests are merged fastest.

By contributing you agree that your contributions are licensed under the MIT License.
