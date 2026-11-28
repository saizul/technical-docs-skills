---
name: readme-writer
description: Write a new README.md or improve an existing one, and score it 0-100 with a deterministic checklist script (title, one-paragraph pitch, installation, usage with a runnable example, code block languages, license, contributing, where to get help, badges, table of contents for long files, heading levels, leftover TODO/lorem ipsum placeholders). Builds the README from the real project (package manifest, CLI --help, tests, CI files) instead of inventing features. Use when the user asks to write, rewrite, review, improve or "make professional" a README, prepares a repository for open source or a release, asks why nobody uses their project, or wants a README quality gate in CI.
license: MIT
compatibility: Python 3.8+ standard library only. Offline and read-only.
metadata:
  author: Saizul Amin
  version: "0.1.0"
---

# README writer

A README answers five questions in order: what is this, why should I care, how do I install
it, how do I use it, where do I go next. Write it from facts in the repository, then score it.

Paths below are relative to this skill's folder (in Claude Code: `${CLAUDE_SKILL_DIR}`).

## When to use

- "Write a README for this repo", "improve / review my README", "make it look professional"
- Preparing a project for open source, a first release, a package registry or a portfolio
- A README quality check in CI or pre-commit

## When not to use

- Broken links or anchors in the README: `docs-link-checker`
- Prose style (passive voice, jargon, inclusive language): `docs-style-lint`
- Checking that the README's code samples actually run: `code-sample-tester`
- Full documentation sites with tutorials and guides: `diataxis-docs`

## Workflow

1. **Score what exists (read-only).**
   ```bash
   python3 scripts/readme_score.py README.md
   python3 scripts/readme_score.py README.md --json
   ```
   Exit 1 when the score is below `--min-score` (default 70). No README yet: skip to step 2.
2. **Collect facts. Never invent features, commands or numbers.** Read:
   - the manifest: `pyproject.toml`, `package.json`, `Cargo.toml`, `go.mod`, `composer.json`
     (name, description, version, license, entry points, scripts, runtime version)
   - CLI help: run the tool with `--help` if it is safe and installed
   - the public API: exported functions or the main module (see `api-reference-generator`)
   - tests and examples folders for real usage; CI workflow files for badges
   - `LICENSE`, `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, issue templates
   If a fact is missing (who the project is for, a support channel), ask the user or leave a
   clearly marked question for them, not a made-up answer.
3. **Choose the shape.** Library, CLI, app or service. Start from
   [assets/README-template.md](assets/README-template.md) and delete sections that do not
   apply. Section order and wording rules: [references/readme-guide.md](references/readme-guide.md).
4. **Write the top screen first.** Title, badges that work (CI, version, license), and one
   paragraph saying what it does, for whom and why it is different. Then the shortest path
   to a working result: install command plus a minimal example with its real output.
5. **Write the rest.** Usage (common tasks, configuration), requirements, FAQ or
   troubleshooting for real issues, contributing, license. Every command goes in a fenced
   block with a language (`bash`, `python`, `json`). Use relative links to repository files.
6. **Check it.**
   ```bash
   python3 scripts/readme_score.py README.md --min-score 85
   ```
   If the other skills are installed, also run the link checker, the style linter and the
   code sample tester on the README.
7. **Show the result as a diff or full file** and wait for approval before overwriting an
   existing README.

## Decision points

- README over ~300 lines: keep the top screen, move long guides to `docs/` and link them.
- Monorepo: one short root README that maps packages to their own READMEs.
- Private or internal project: skip badges and stars; add owner/team and runbook links.
- Do not add a badge for a service the project does not use.

## Output

```text
README score: 58 -> 92 (grade A)
Added: one-paragraph description, Installation (pip), Usage with real output,
       Getting help (issues link), License section, languages on 4 code blocks
Questions for you: target users? supported Python versions beyond 3.10?
[full README.md or unified diff]
```
