# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-11-28

### Added

- `readme-writer`: `readme_score.py` (0-100 checklist score with fixes), README template
  and section guide.
- `docs-link-checker`: `check_links.py` for relative links, images, GitHub-style anchors,
  case mismatches, undefined and unused reference links; external checks opt-in with `--external`.
- `api-reference-generator`: `api_ref.py` generating Markdown from Python docstrings
  (Google and NumPy styles, parsed with `ast`) and OpenAPI 3, with coverage checks.
- `changelog-keeper`: `changelog_lint.py` with Keep a Changelog lint, SemVer bump
  suggestion and `--release` that moves [Unreleased] and updates compare links.
- `architecture-decision-records`: `adr.py` to create Nygard or MADR records, supersede
  decisions, generate the index and lint an ADR folder.
- `docs-style-lint`: `style_lint.py` for passive voice, long sentences, filler and wordy
  phrases, inclusive language and repeated words, with directives and project terms.
- `diataxis-docs`: `diataxis_check.py` to classify pages, check per-type structure, flag
  mixed pages and print templates.
- `code-sample-tester`: `check_code_blocks.py` to syntax-check Python, pycon, shell,
  console, JSON and TOML blocks and optionally run Python blocks in an isolated subprocess.
- Claude Code plugin marketplace manifest, `tools/validate_skills.py`, CI and release workflows.

[Unreleased]: https://github.com/saizul/technical-docs-skills/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/saizul/technical-docs-skills/releases/tag/v0.1.0
