---
name: diataxis-docs
description: Plan, write and restructure documentation with the Diataxis framework (tutorials, how-to guides, reference, explanation). A script classifies each Markdown page (front matter or text signals), checks the structure its type needs - learning outcome, prerequisites, numbered steps, visible results and next steps for tutorials; goal title, before-you-begin, steps and a verify step for how-tos; tables and neutral tone for reference; no procedures in explanation - flags mixed pages to split, reports coverage across the four types, and prints page templates. Use when the user asks to write a tutorial, getting-started guide, how-to guide or concept page, organise or restructure docs, plan a docs site or information architecture, fix docs that "are hard to follow", or apply Diataxis.
license: MIT
compatibility: Python 3.8+ standard library only. Offline and read-only.
metadata:
  author: Saizul Amin
  version: "0.1.0"
---

# Diataxis docs

Every page serves one need: learning (tutorial), doing a task (how-to), looking something
up (reference) or understanding (explanation). Most unclear docs mix two of these.

Paths below are relative to this skill's folder (in Claude Code: `${CLAUDE_SKILL_DIR}`).

## When to use

- "Write a getting-started tutorial", "a how-to for rotating keys", "a page explaining our caching"
- "Our docs are hard to follow", "restructure / reorganise the docs folder"
- Planning the navigation of a docs site; reviewing a docs pull request for structure

## When not to use

- Generated API reference: `api-reference-generator`
- README only: `readme-writer`; prose style: `docs-style-lint`; links: `docs-link-checker`
- Decision records: `architecture-decision-records`

## Workflow

1. **Audit what exists (read-only).**
   ```bash
   python3 scripts/diataxis_check.py docs/
   python3 scripts/diataxis_check.py docs/ --json
   python3 scripts/diataxis_check.py docs/guides --type how-to --fail-on warning
   ```
   The type comes from front matter (`diataxis: how-to`), then `--type`, then inference;
   inference is a hint, so read the page before relabelling it.
2. **Decide the page type** from the reader's need, using the compass in
   [references/diataxis.md](references/diataxis.md): action or cognition? study or work?
   A page that answers two needs becomes two pages that link to each other.
3. **Start from a template.**
   ```bash
   python3 scripts/diataxis_check.py --scaffold tutorial --title "Build your first pipeline"
   python3 scripts/diataxis_check.py --scaffold how-to --title "Rotate API keys"
   python3 scripts/diataxis_check.py --scaffold reference --title "CLI options"
   python3 scripts/diataxis_check.py --scaffold explanation --title "How caching works"
   ```
4. **Write by the type's rules** (full checklists in the reference):
   - Tutorial: one guaranteed path, every step produces a visible result, no choices, minimal explanation.
   - How-to: title is the goal, assumes competence, numbered steps, a verify step, troubleshooting.
   - Reference: complete, accurate, consistent structure, neutral; mirrors the product's structure.
   - Explanation: why and how it fits together, trade-offs and alternatives, links to the others.
   Test every command you put in a tutorial or how-to (see `code-sample-tester`).
5. **Restructure mixed pages.** Move long background out of tutorials and how-tos into an
   explanation page; move option tables into reference; leave a one-line link behind.
   Propose the new file layout and the moves before changing files, and keep old URLs
   working (redirects or stub pages) when docs are published.
6. **Re-run the check** and report coverage: a project with no tutorial or no how-to guides
   has a gap worth naming.

## Output

```text
docs/caching.md: how-to (front matter)
  WARNING verify: add a 'Verify' step that proves the goal was reached
  WARNING mixed-explanation: long background paragraphs: link to an explanation page instead
coverage: tutorial 0, how-to 6, reference 3, explanation 1

Plan: split docs/caching.md into how-to/configure-caching.md + explanation/caching.md;
add tutorials/first-project.md (outline below).
```
