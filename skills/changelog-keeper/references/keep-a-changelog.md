# Keep a Changelog 1.1.0 in practice

Source: https://keepachangelog.com/en/1.1.0/ and https://semver.org/

## Skeleton

```markdown
# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.0.0] - 2026-01-15

### Added

- First stable release.

[Unreleased]: https://github.com/OWNER/REPO/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/OWNER/REPO/releases/tag/v1.0.0
```

## Section types (in this order)

| Type | For |
| --- | --- |
| Added | new features |
| Changed | changes in existing behaviour |
| Deprecated | features that will be removed later |
| Removed | features removed now |
| Fixed | bug fixes |
| Security | vulnerabilities fixed (link the advisory/CVE) |

## Writing entries

- Write for users: "Add `--json` to `export`", not "refactor exporter class".
- Say what changes for the reader and what to do: "**BREAKING:** `config.yml` is no longer
  read; rename it to `config.toml`."
- One change per bullet; link the PR or issue: `(#123)`.
- Do not paste commit logs. Merge commits, typo fixes, CI and dependency bumps without user
  impact do not belong in the changelog.
- Yanked releases: `## [1.2.1] - 2026-02-01 [YANKED]`.
- Dates are ISO 8601 (`YYYY-MM-DD`). Newest version first.

## Mapping Conventional Commits

| Commit type | Changelog type |
| --- | --- |
| `feat` | Added (or Changed when it alters behaviour) |
| `fix` | Fixed |
| `perf` | Changed |
| `deprecate`, `feat!` with deprecation | Deprecated |
| `feat!`, `fix!`, `BREAKING CHANGE:` footer | Changed/Removed with **BREAKING** |
| `security`, fixes for advisories | Security |
| `docs`, `chore`, `ci`, `test`, `refactor`, `style`, `build` | usually omitted |

## Lint checks

| Check | Severity |
| --- | --- |
| title, unreleased-missing | warning |
| unreleased-position, unreleased-duplicate | error |
| version-format, version-duplicate, version-order | error |
| date-missing, date-format, date-order | error |
| date-future, heading-extra, version-brackets | warning |
| section-type, section-duplicate | error |
| section-case, section-empty, entry-format, uncategorized, release-empty | warning |
| link-missing, link-orphan | warning (info for Unreleased) |
| format-note | info |
