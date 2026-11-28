---
name: architecture-decision-records
description: Write and maintain Architecture Decision Records (ADRs) - create numbered NNNN-title.md files from Michael Nygard or MADR templates, supersede old decisions with links in both directions, generate an index table (number, title, status, date) between markers in docs/adr/README.md, and lint an ADR folder for bad file names, duplicate or missing numbers, missing title, status, date or Context/Decision/Consequences sections, invalid statuses and broken supersede links. Drafts the context, options and consequences from the conversation and the code. Use when the user asks to record, document or write up an architecture or technical decision, create an ADR, set up docs/adr, compare options for a design choice, supersede or deprecate a decision, or review and index existing ADRs.
license: MIT
compatibility: Python 3.8+ standard library only. Offline; creates or edits files only with --write.
metadata:
  author: Saizul Amin
  version: "0.1.0"
---

# Architecture decision records

An ADR captures one decision: the context, the options, what was decided and what follows
from it. Records are immutable once accepted; a new ADR supersedes an old one.

Paths below are relative to this skill's folder (in Claude Code: `${CLAUDE_SKILL_DIR}`).

## When to use

- "Write an ADR for moving to PostgreSQL", "document why we chose X over Y"
- "Set up architecture decision records in this repo"
- "We are replacing decision 7", "deprecate the old caching ADR"
- Reviewing an ADR folder, or building its index

## When not to use

- Release notes or change history: `changelog-keeper`
- Explaining how a system works today (not a decision): an explanation page, see `diataxis-docs`
- A decision that is cheap to reverse and affects one file: a code comment or pull request description is enough

## Workflow

1. **Find the ADR folder.** Look for `docs/adr`, `docs/decisions`, `adr/` or `doc/architecture/decisions`
   (adr-tools default). Pass it with `--dir`. None yet: propose `docs/adr` with ADR 1 "Record
   architecture decisions". Note the style in use (Nygard `## Status` or MADR front matter).
2. **Lint and list what exists (read-only).**
   ```bash
   python3 scripts/adr.py --dir docs/adr lint
   python3 scripts/adr.py --dir docs/adr index
   ```
   Read related ADRs before writing a new one; it may supersede or contradict them.
3. **Gather the decision.** Ask for (or find in the conversation, issues and code): the
   problem and constraints, the options really considered, the chosen option and why, who
   decided, and the known downsides. Guidance and examples:
   [references/adr-guide.md](references/adr-guide.md).
4. **Create the file.** Preview first, then write after approval:
   ```bash
   python3 scripts/adr.py --dir docs/adr new "Use PostgreSQL for orders" --template madr
   python3 scripts/adr.py --dir docs/adr new "Use PostgreSQL for orders" --template madr --write
   python3 scripts/adr.py --dir docs/adr new "Move sessions to Redis" --supersedes 4 --write
   ```
   `--supersedes N` links the new ADR to N and sets N's status to "Superseded by ...".
   Default status is Proposed; set Accepted only when the user says it was decided.
5. **Fill in the sections** with specific facts: numbers, versions, costs, dates. Keep it to
   one or two pages. State consequences honestly, including what gets harder.
6. **Update the index and re-lint.**
   ```bash
   python3 scripts/adr.py --dir docs/adr index --write
   python3 scripts/adr.py --dir docs/adr lint
   ```
   `index --write` replaces the table between `<!-- adrlog -->` and `<!-- adrlogstop -->`
   in README.md or index.md (appending the markers if missing, creating README.md if absent).
7. **Never rewrite an accepted ADR's decision.** Fix typos or add links only; for a changed
   decision, create a new ADR that supersedes it.

## Output

```text
Created docs/adr/0012-move-sessions-to-redis.md (Proposed, supersedes 0004)
Updated docs/adr/0004-store-sessions-in-postgres.md: Superseded by 0012
Index: 12 ADRs. Lint: 0 errors.
Open questions for the decision owner: expected peak sessions? Redis managed or self-hosted?
```
