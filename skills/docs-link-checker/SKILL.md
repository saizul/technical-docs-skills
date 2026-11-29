---
name: docs-link-checker
description: Find broken links in Markdown documentation with an offline script - relative file links and images that point nowhere, in-page anchors that match no heading (GitHub slug rules, duplicate headings, HTML ids), file-name case mismatches that only break on Linux/GitHub, undefined and unused reference links, empty links, root-relative paths - while ignoring code blocks, inline code and HTML comments. External http(s) links are checked only when explicitly requested with --external. JSON output and CI exit codes. Use when the user asks to check, fix or validate links in docs, a README or a docs folder, sees 404s after moving or renaming files or headings, restructures documentation, or wants a link check in CI or pre-commit.
license: MIT
compatibility: Python 3.8+ standard library only. Offline by default; --external makes HTTP HEAD/GET requests.
metadata:
  author: Saizul Amin
  version: "0.1.0"
---

# Docs link checker

Deterministic link checking for Markdown. The script finds every broken relative link and
anchor without network access; you decide the right fix.

Paths below are relative to this skill's folder (in Claude Code: `${CLAUDE_SKILL_DIR}`).

## When to use

- "Check the links in our docs", "are there broken links in the README?"
- After renaming or moving files or headings, or splitting a long page
- 404s reported on GitHub, a docs site or a package page
- Adding a link check to CI or a pre-commit hook

## When not to use

- Crawling a deployed website (rendered HTML, redirects, JavaScript): use a crawler such as lychee or linkinator
- Anchors in non-Markdown targets (source line anchors like `#L10`, HTML pages): not checkable offline
- Prose problems: `docs-style-lint`; README completeness: `readme-writer`

## Workflow

1. **Run offline first (read-only).** From the repository root so `/path` links resolve:
   ```bash
   python3 scripts/check_links.py README.md docs/
   python3 scripts/check_links.py . --exclude 'node_modules' --exclude 'CHANGELOG.md' --json
   python3 scripts/check_links.py docs --root docs     # site where '/' means the docs folder
   ```
   Exit 1 = errors, 2 = bad arguments. Unused reference definitions are warnings
   (`--strict` makes them fail).
2. **External links only if the user wants them.** They need network access, are slow, and
   some sites block bots or rate-limit (403/429), so treat those as "check by hand":
   ```bash
   python3 scripts/check_links.py docs --external --timeout 10 --workers 4 --ignore 'localhost|127\.0\.0\.1'
   ```
3. **Fix by kind** (details and slug rules in [references/link-rules.md](references/link-rules.md)):
   - `missing-file`: find where the file went (`git log --follow --name-status -- old/path.md`,
     or search by name) and update the link; if it was deleted, link the replacement or remove the link.
   - `missing-anchor`: use the suggested `did you mean` slug, or the current heading's slug.
     If many pages link to an old heading, add `<a id="old-slug"></a>` above the renamed heading.
   - `case-mismatch`: match the real file name exactly; macOS and Windows hide this bug.
   - `undefined-reference` / `unused-reference`: add the `[ref]: url` definition or remove it.
   - `external-broken`: replace with the new URL or an archived copy; do not delete silently.
4. **Propose the edits as a list or a diff.** Never rename files or headings to make links
   pass without asking: other sites may link to them.
5. **Re-run** until it exits 0 and show the before/after counts.

## CI usage

```yaml
- run: python3 path/to/check_links.py README.md docs/          # offline, fast, deterministic
# optional, scheduled weekly rather than on every pull request:
- run: python3 path/to/check_links.py docs --external --ignore 'example\.com'
```

## Output

```text
README.md:6:16: ERROR missing-anchor: anchor '#instalation' not found (did you mean #installation?)
docs/setup.md:12:3: ERROR case-mismatch: file exists as 'guide.md' (case differs)
4 file(s), 2 error(s), 0 warning(s), 12 external skipped (use --external)

Fixes: 2 edits (diff below). External links were not checked; say if you want that.
```
