# README guide

## Section order

| Order | Section | Required for | Notes |
| --- | --- | --- | --- |
| 1 | Title (H1) | all | The package or repository name, exactly as people install it |
| 2 | Badges | public projects | CI, latest release, license; maybe downloads or coverage. Max one line |
| 3 | Description | all | 1-3 sentences: what, for whom, why. No history, no "this repository contains" |
| 4 | Demo | apps, CLIs | Screenshot, GIF or terminal output; keep images under 1 MB |
| 5 | Installation | all | Exact commands per package manager; runtime versions |
| 6 | Usage / Quick start | all | Smallest example that produces a visible result, with output |
| 7 | Configuration | if any | Table of options, env vars, defaults |
| 8 | Documentation links | larger projects | Link the tutorial, how-to guides, reference |
| 9 | FAQ / Troubleshooting | if real questions exist | From issues, not invented |
| 10 | Getting help | public projects | Issues, discussions, chat |
| 11 | Contributing | public projects | Link CONTRIBUTING.md; one line on how to run tests |
| 12 | License | all | Name it and link LICENSE |

Add a table of contents when the file is longer than about 150 lines.

## Writing rules

- Write for someone who found the repository five seconds ago. Lead with the result.
- Use the second person and the imperative: "Install the package", not "The package can be installed".
- Show real output. Copy it from a run; do not type what you expect.
- One command per line in code blocks; mark blocks with a language. Avoid `$ ` prompts in
  `bash` blocks so commands can be copied (use a `console` block when you show output).
- Prefer relative links (`docs/setup.md`) for repository files; they work on forks and branches.
- Do not promise features from the roadmap in the description.
- Keep version numbers out of prose unless they are requirements; they go stale.
- Images need alt text that says what they show.

## Badges

| Badge | Markdown |
| --- | --- |
| GitHub Actions | `[![CI](https://github.com/OWNER/REPO/actions/workflows/ci.yml/badge.svg)](https://github.com/OWNER/REPO/actions/workflows/ci.yml)` |
| Release | `[![Release](https://img.shields.io/github/v/release/OWNER/REPO)](https://github.com/OWNER/REPO/releases)` |
| PyPI | `[![PyPI](https://img.shields.io/pypi/v/PACKAGE)](https://pypi.org/project/PACKAGE/)` |
| npm | `[![npm](https://img.shields.io/npm/v/PACKAGE)](https://www.npmjs.com/package/PACKAGE)` |
| License | `[![License](https://img.shields.io/github/license/OWNER/REPO)](LICENSE)` |

## What the score checks

| Check | Points | Passes when |
| --- | --- | --- |
| title | 10 | first heading is a single H1 |
| description | 10 | a paragraph of 40+ characters before the second heading (5 points if shorter) |
| install | 15 | a heading mentions install, setup, getting started, quick start or requirements |
| usage | 15 | a heading mentions usage, example(s), quick start, tutorial or demo |
| code-example | 5 | at least one fenced code block |
| code-language | 5 | every fenced block names a language (partial credit) |
| license | 10 | a License heading or a link to LICENSE |
| contributing | 5 | a Contributing/Development heading or a mention of CONTRIBUTING |
| support | 5 | a Support/Help/FAQ heading or a link to issues or discussions |
| badges | 5 | an image from shields.io, a CI badge or similar |
| toc | 5 | file is short, or a contents list exists |
| heading-structure | 5 | no skipped levels (H2 -> H4) and only one H1 |
| no-placeholders | 5 | no TODO, TBD, FIXME, lorem ipsum, `<your-...>`, "coming soon" outside code |

The score measures completeness, not quality. A 100 README can still be unclear; read it as
a new user would and run the examples.
