# Link rules

## What counts as a link

| Syntax | Checked |
| --- | --- |
| `[text](path.md)`, `[text](path.md#anchor)`, `[text](#anchor)` | yes |
| `![alt](img/x.png)` and `[![badge](img)](url)` (both destinations) | yes |
| `[text][ref]`, `[ref][]`, `[ref]` with a `[ref]: url` definition | yes (case-insensitive labels) |
| `<a href="...">`, `<img src="...">`, `<source src="...">` | yes |
| `https://`, `http://`, `//host` | only with `--external` |
| `mailto:`, `tel:`, `ftp:`, `data:` and other schemes | no |
| anything inside fenced code, inline code or `<!-- comments -->` | no |

Paths are URL-decoded (`file%20name.md`), and `?query` parts are ignored. A leading `/` is
resolved against `--root` (default: the current directory), matching how GitHub renders
repository-root links.

## Anchor slugs (GitHub style)

1. Take the heading text; links become their text, HTML tags and `` ` `` `*` are removed.
2. Lowercase.
3. Remove every character that is not a letter, digit, space, hyphen or underscore.
4. Replace each space with a hyphen (no collapsing: `A  B` -> `a--b`).
5. Duplicate headings get `-1`, `-2`, ... in order.

| Heading | Anchor |
| --- | --- |
| `## Installation` | `#installation` |
| ``## API `v2` (beta)`` | `#api-v2-beta` |
| `## What's new?` | `#whats-new` |
| `## Setup steps` (second time) | `#setup-steps-1` |
| `## C++ & Rust` | `#c--rust` |

Explicit anchors also count: `<a id="x"></a>`, `<a name="x"></a>`, any `id="x"` attribute.

Other renderers differ: MkDocs (`toc` extension) and Docusaurus use similar but not identical
rules (Docusaurus supports `{#custom-id}`); check the site generator if the docs are not read on GitHub.

## Known limits

- Links built by templates or MDX components are invisible to a static check.
- Indented (4-space) code blocks are treated as prose.
- External checks use HEAD and fall back to GET on 403/405/429/501. Some sites still answer
  bots with 403 or 999 (LinkedIn); add `--ignore` for them and check by hand.
