---
name: docs-style-lint
description: Lint and edit documentation prose with a deterministic Markdown-aware script - passive voice, sentences over 30 words, filler and condescending words (simply, just, easy, obviously), wordy phrases and jargon (utilize, leverage, in order to, e.g., i.e.), non-inclusive terms (whitelist/blacklist, master/slave, sanity check, guys, dummy, man-hours) with suggested replacements, repeated words, and optional future tense - skipping code blocks, inline code, URLs, front matter and HTML, with inline disable comments, a JSON config for project terms, and CI exit codes. Then rewrite the flagged sentences in plain, active, inclusive language. Use when the user asks to proofread, copy-edit, tighten or review docs for style, clarity, readability, plain language or inclusive language, apply a style guide (Google, Microsoft), or add a prose linter to CI.
license: MIT
compatibility: Python 3.8+ standard library only. Offline and read-only.
metadata:
  author: Saizul Amin
  version: "0.1.0"
---

# Docs style lint

The script finds candidates mechanically; you decide which ones to change and rewrite them
so the meaning stays exact. Not every passive sentence is wrong.

Paths below are relative to this skill's folder (in Claude Code: `${CLAUDE_SKILL_DIR}`).

## When to use

- "Proofread / copy-edit these docs", "make this clearer", "check for inclusive language"
- "Apply the Google developer style guide to our docs"
- Reviewing a docs pull request; adding a prose lint step to CI

## When not to use

- Spelling: use a spell checker (codespell, cspell) with a project word list
- Broken links: `docs-link-checker`; page structure and doc type: `diataxis-docs`
- Projects already using Vale with a style package: extend the Vale config instead; this
  script is a dependency-free alternative

## Workflow

1. **Run the linter (read-only).**
   ```bash
   python3 scripts/style_lint.py docs/ README.md
   python3 scripts/style_lint.py docs/ --json --fail-on suggestion
   python3 scripts/style_lint.py docs/ --only inclusive-language,repeated-word
   python3 scripts/style_lint.py docs/ --config assets/style-lint.example.json
   python3 scripts/style_lint.py --list-rules
   ```
   Exit 1 when findings reach `--fail-on` (default `warning`: inclusive language, long
   sentences, repeated words).
2. **Triage.** Fix every error and warning; treat suggestions as candidates. Rule details,
   false positives and rewrite patterns: [references/rules.md](references/rules.md).
   - Keep terms that are literal names: a `master` branch someone else owns, an API field
     called `whitelist`. Put them in code formatting, or add a disable comment.
   - Keep passive voice when the actor is unknown or unimportant ("The file is deleted after 30 days").
3. **Rewrite.** Active voice with a named actor ("The server reads the file"), second person
   and imperative for instructions ("Run", not "You should run"), present tense, one idea per
   sentence, plain words. Never change code, commands, product names or meaning.
4. **Show the changes** as a diff grouped by file and wait for approval before editing.
5. **Re-run** and report before/after counts.
6. **Project conventions.** Copy [assets/style-lint.example.json](assets/style-lint.example.json)
   to the repository (for example `.style-lint.json`) to add product terms or disable rules,
   and document the inline directives for writers:
   `<!-- style-lint-disable-next-line -->`, `<!-- style-lint-disable passive-voice -->` ...
   `<!-- style-lint-enable -->`.

## Output

```text
docs/setup.md: 2 warnings, 5 suggestions -> 0 warnings, 1 suggestion (kept: passive voice, actor unknown)

- The configuration file is read by the server at startup. Simply add the token to the whitelist.
+ The server reads the configuration file at startup. Add the token to the allowlist.
```
