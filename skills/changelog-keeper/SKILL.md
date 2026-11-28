---
name: changelog-keeper
description: Keep CHANGELOG.md in Keep a Changelog 1.1.0 format with a lint script - [Unreleased] on top, SemVer versions in descending order, ISO dates (no future or impossible dates), only Added/Changed/Deprecated/Removed/Fixed/Security sections, no duplicate versions or sections, no empty sections, entries as list items, compare links at the bottom - plus a release command that moves [Unreleased] into a new version, suggests the SemVer bump from the entries, and updates the compare links. Writes user-facing entries from commits and pull requests. Use when the user asks to update, write, lint or fix a changelog, draft release notes, cut or prepare a release, decide the next version number, or convert git log output into a changelog.
license: MIT
compatibility: Python 3.8+ standard library only. Offline; changes files only with --write.
metadata:
  author: Saizul Amin
  version: "0.1.0"
---

# Changelog keeper

A changelog is for humans: what changed for users, grouped by type, newest first. The
script enforces the format and does the mechanical release step; you write good entries.

Paths below are relative to this skill's folder (in Claude Code: `${CLAUDE_SKILL_DIR}`).

## When to use

- "Update the changelog", "write release notes for 2.4.0", "what changed since v1.3?"
- "Lint / fix our CHANGELOG.md", "what should the next version be?"
- Preparing a release or a release pull request
- Adding a changelog check to CI

## When not to use

- Fully automated changelogs from Conventional Commits (release-please, semantic-release,
  git-cliff): configure that tool instead; this skill can still lint its output
- GitHub Release text only: write it from the new version section, no file change needed
- Documenting a design decision: `architecture-decision-records`

## Workflow

1. **Lint the current file (read-only).**
   ```bash
   python3 scripts/changelog_lint.py CHANGELOG.md
   python3 scripts/changelog_lint.py CHANGELOG.md --fail-on warning --json
   ```
   No changelog yet: create one from [references/keep-a-changelog.md](references/keep-a-changelog.md).
2. **Collect changes since the last release.**
   ```bash
   git describe --tags --abbrev=0                      # last tag
   git log --no-merges --pretty='%h %s' v1.4.0..HEAD   # commits since it
   gh pr list --state merged --search 'merged:>2026-01-01' --limit 100   # if gh is available
   ```
3. **Write entries for users, not commits.** One line per user-visible change, in the
   imperative or past tense used by the file, with the PR or issue number. Group under the six
   types; mark breaking changes with **BREAKING** and say what users must do. Skip internal
   refactors, CI and test changes unless they affect users. Rules and examples:
   [references/keep-a-changelog.md](references/keep-a-changelog.md).
4. **Show the new [Unreleased] entries** and get approval before editing the file.
5. **Cut a release when asked.**
   ```bash
   python3 scripts/changelog_lint.py CHANGELOG.md --suggest-bump
   python3 scripts/changelog_lint.py CHANGELOG.md --release auto              # preview to stdout
   python3 scripts/changelog_lint.py CHANGELOG.md --release 2.0.0 --date 2026-12-01 --write
   ```
   `--release` refuses versions that are not newer than the latest one or an empty
   [Unreleased]. It updates `[Unreleased]: .../compare/vX...HEAD` and adds the new compare
   link when that pattern exists. Bump rules: Removed or BREAKING -> major (minor while 0.x),
   Added or Deprecated -> minor, otherwise patch. The user decides; the suggestion is a hint.
6. **Re-lint** and show the final section. Do not tag, push or publish a release unless the
   user asks; give them the commands (`git tag -a v2.0.0 -m "v2.0.0"`, `gh release create`).

## Output

```text
CHANGELOG.md: 0 errors, 1 warning (link-missing [1.4.0])
Suggested version: 1.5.0 (minor: Added entries)

## [1.5.0] - 2026-12-01
### Added
- `export --json` for machine-readable output (#212)
### Fixed
- Crash when the config file is empty (#215)
```
