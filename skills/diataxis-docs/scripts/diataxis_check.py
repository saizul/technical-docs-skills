#!/usr/bin/env python3
"""Classify Markdown docs into Diataxis types (tutorial, how-to, reference, explanation)
and check that each page has the structure its type needs.

The type comes from front matter (`diataxis: how-to` or `type: tutorial`), from --type,
or is inferred from signals in the text. Mixed pages (for example a how-to that turns
into a long explanation) are reported so they can be split.

Also prints page templates: --scaffold how-to --title "Rotate API keys".

Exit codes: 0 = ok, 1 = structure problems at/above --fail-on, 2 = error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

TYPES = ["tutorial", "how-to", "reference", "explanation"]
ALIASES = {
    "howto": "how-to",
    "how-to-guide": "how-to",
    "guide": "how-to",
    "tutorials": "tutorial",
    "concept": "explanation",
    "concepts": "explanation",
    "discussion": "explanation",
    "background": "explanation",
    "ref": "reference",
}
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
HEADING_RE = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
STEP_RE = re.compile(r"^\s{0,3}\d+[.)]\s+\S")
STEP_HEADING_RE = re.compile(r"^(step\s+\d+|\d+[.)]\s)", re.I)
IMPERATIVE = (
    "add allow build change check choose clone configure connect create debug define delete deploy disable "
    "download edit enable export find fix generate get import install integrate run make manage migrate monitor "
    "move open publish remove rename replace reset restore rotate schedule secure send set share sign start stop "
    "switch test troubleshoot update upgrade upload use verify write"
).split()

TEMPLATES = {
    "tutorial": """---
diataxis: tutorial
---

# {title}

In this tutorial you will build ... By the end you will have a working ... and know how to ...

## What you need

- ...

## Step 1: ...

Do this:

```bash
command
```

You should see:

```text
output
```

## Step 2: ...

## Step 3: ...

## What you built

You built ... Along the way you learned to ...

## Next steps

- How-to: ...
- Explanation: ...
""",
    "how-to": """---
diataxis: how-to
---

# How to {title_lower}

This guide shows you how to ... Use it when ...

## Before you begin

- You have ...

## Steps

1. ...

   ```bash
   command
   ```

2. ...

## Verify

Run ... and check that ...

## Troubleshooting

- If you see `error`, ...

## Related

- Reference: ...
""",
    "reference": """---
diataxis: reference
---

# {title}

One sentence on what this page describes.

## Synopsis

```text
tool command [OPTIONS] ARG
```

## Options

| Option | Type | Default | Description |
| --- | --- | --- | --- |
| `--flag` | string | `none` | ... |

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | success |

## Examples

```bash
tool command --flag value
```
""",
    "explanation": """---
diataxis: explanation
---

# {title}

Why this topic matters and what this page covers.

## Background

...

## How it works

...

## Trade-offs and alternatives

...

## Further reading

- Tutorial: ...
- Reference: ...
""",
}


def analyse(text: str) -> dict:
    fm: dict[str, str] = {}
    body = text
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            for line in text[4:end].splitlines():
                m = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
                if m:
                    fm[m.group(1).lower()] = m.group(2).strip().strip("\"'").lower()
            body = text[end + 4 :]
    headings, steps, paragraphs, code_blocks, tables, links = [], 0, [], 0, 0, 0
    fence = False
    para: list[str] = []
    for line in body.splitlines():
        if FENCE_RE.match(line):
            if not fence:
                code_blocks += 1
            fence = not fence
            continue
        if fence:
            continue
        h = HEADING_RE.match(line)
        if h:
            headings.append((len(h.group(1)), h.group(2)))
        if STEP_RE.match(line):
            steps += 1
        if line.lstrip().startswith("|") and line.count("|") >= 2:
            tables += 1
        links += len(re.findall(r"\]\([^)]+\)", line))
        if not line.strip() or h or line.lstrip().startswith(("|", "-", "*", ">")) or STEP_RE.match(line):
            if para:
                paragraphs.append(" ".join(para))
                para = []
            continue
        para.append(line.strip())
    if para:
        paragraphs.append(" ".join(para))
    prose = " ".join(paragraphs).lower()
    words = len(re.findall(r"\w+", prose))
    title = next((t for lv, t in headings if lv == 1), "")
    lower_heads = [t.lower() for _, t in headings]
    step_heads = sum(1 for t in lower_heads if STEP_HEADING_RE.match(t))
    long_paras = [p for p in paragraphs if len(p.split()) > 120]

    def count(pattern: str) -> int:
        return len(re.findall(pattern, prose))

    s = {t: 0.0 for t in TYPES}
    tl = title.lower()
    if re.search(r"tutorial|getting started|your first|learn|walkthrough|quickstart|quick start", tl):
        s["tutorial"] += 3
    if re.match(r"how (to|do i)\b", tl) or (tl.split()[:1] and tl.split()[0] in IMPERATIVE):
        s["how-to"] += 3
    if re.search(r"reference|api|cli|options|configuration|settings|commands?\b|parameters|glossary|schema", tl):
        s["reference"] += 3
    if re.search(r"\b(about|why|understanding|overview|concepts?|architecture|design|background|explained)\b", tl):
        s["explanation"] += 3
    s["tutorial"] += 2 * count(r"in this tutorial|you will (learn|build|create)|you'll (learn|build)|by the end")
    s["tutorial"] += count(r"\bwe (will|'ll|are going to)\b|\blet's\b|you should (now )?see")
    s["tutorial"] += 0.5 * step_heads
    s["how-to"] += 2 * count(r"this guide (shows|explains how)|how to\b|before you begin|prerequisites")
    s["how-to"] += 0.3 * steps
    s["how-to"] += 1.5 * sum(1 for t in lower_heads if re.match(r"(steps|verify|troubleshoot|before you begin)", t))
    s["reference"] += 0.3 * tables + 0.2 * code_blocks
    s["reference"] += 1.5 * sum(
        1
        for t in lower_heads
        if re.match(r"(parameters|options|arguments|returns|fields|syntax|synopsis|exit codes)", t)
    )
    s["explanation"] += count(r"\bbecause\b|\bwhy\b|trade-?offs?|\bhistory\b|in contrast|\balternatives?\b")
    s["explanation"] += 1.5 * len(long_paras) + (2 if words > 600 and steps < 3 and code_blocks < 3 else 0)
    ranked = sorted(TYPES, key=lambda t: -s[t])
    declared = fm.get("diataxis") or fm.get("type") or fm.get("doc_type")
    declared = ALIASES.get(declared or "", declared)
    return {
        "title": title,
        "declared": declared if declared in TYPES else None,
        "inferred": ranked[0] if s[ranked[0]] > 0 else None,
        "runner_up": ranked[1] if s[ranked[1]] > 0 else None,
        "scores": {k: round(v, 1) for k, v in s.items()},
        "headings": lower_heads,
        "steps": steps,
        "step_headings": step_heads,
        "code_blocks": code_blocks,
        "table_rows": tables,
        "links": links,
        "words": words,
        "long_paragraphs": len(long_paras),
        "prose": prose,
    }


def has_heading(a: dict, pattern: str) -> bool:
    return any(re.search(pattern, h) for h in a["headings"])


def check(a: dict, doc_type: str) -> list[dict]:
    out: list[dict] = []

    def add(sev: str, cid: str, msg: str) -> None:
        out.append({"severity": sev, "check": cid, "message": msg})

    if not a["title"]:
        add("error", "title", "add a single '# Title'")
    procedural = a["steps"] + a["step_headings"]
    if doc_type == "tutorial":
        if not re.search(r"you will|you'll|by the end|in this tutorial|we will|we'll", a["prose"][:800]):
            add("warning", "outcome", "say up front what the learner will build or be able to do")
        if not has_heading(a, r"what you need|prerequisites|before you (begin|start)|requirements|setup"):
            add("warning", "prerequisites", "list what the learner needs before starting")
        if procedural < 3:
            add("error", "steps", "a tutorial needs a sequence of steps (numbered list or 'Step N' headings)")
        if a["code_blocks"] == 0:
            add("warning", "hands-on", "tutorials should have concrete commands or code to type")
        if not re.search(r"you should see|output|result|you now have", a["prose"]):
            add("info", "feedback", "show the learner what they should see after key steps")
        if not has_heading(a, r"next steps|what you (built|learned)|summary|recap|where to go"):
            add("warning", "wrap-up", "end with what was achieved and where to go next")
        if a["long_paragraphs"]:
            add(
                "warning", "mixed-explanation", "long explanatory paragraphs: move them to an explanation page and link"
            )
    elif doc_type == "how-to":
        if not (
            re.match(r"how to\b", a["title"].lower()) or a["title"].lower().split()[:1] in [[v] for v in IMPERATIVE]
        ):
            add("info", "title-goal", "title the page by the goal: 'How to ...' or an imperative verb")
        if not has_heading(a, r"before you begin|prerequisites|requirements|you need"):
            add("warning", "prerequisites", "add 'Before you begin' with what must already be true")
        if procedural < 2:
            add("error", "steps", "a how-to needs numbered steps")
        if not has_heading(a, r"verify|check|test|confirm|result|validate"):
            add("warning", "verify", "add a 'Verify' step that proves the goal was reached")
        if re.search(r"in this tutorial|you will learn", a["prose"]):
            add("warning", "mixed-tutorial", "teaching language belongs in a tutorial; keep the guide goal-focused")
        if a["long_paragraphs"] > 1:
            add("warning", "mixed-explanation", "long background paragraphs: link to an explanation page instead")
    elif doc_type == "reference":
        if a["table_rows"] == 0 and a["code_blocks"] == 0 and not has_heading(a, r"parameters|options|fields"):
            add("warning", "structure", "reference pages should use tables, signatures or consistent field lists")
        if a["steps"] > 3:
            add("warning", "mixed-how-to", f"{a['steps']} numbered steps: procedures belong in a how-to guide")
        if re.search(r"\bwe recommend\b|\byou should\b|\bin our opinion\b", a["prose"]):
            add("info", "neutral", "keep reference neutral; move advice to how-to or explanation pages")
        if a["long_paragraphs"]:
            add("warning", "mixed-explanation", "long paragraphs in reference: move discussion to an explanation page")
    elif doc_type == "explanation":
        if procedural > 3:
            add("warning", "mixed-how-to", "numbered steps: move the procedure to a how-to guide and link it")
        if a["code_blocks"] > 4:
            add("info", "code-heavy", "many code blocks: is part of this reference or a tutorial?")
        if a["links"] == 0:
            add("info", "links", "link to the related tutorial, how-to and reference pages")
        if len(a["headings"]) < 2 and a["words"] > 300:
            add("warning", "headings", "break long explanations up with headings")
    if a["declared"] and a["inferred"] and a["declared"] != a["inferred"]:
        if a["scores"][a["inferred"]] >= a["scores"][a["declared"]] + 3:
            add("warning", "type-mismatch", f"declared {a['declared']} but reads like {a['inferred']}")
    return out


def find_files(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            for dirpath, dirnames, filenames in os.walk(p):
                dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d != "node_modules")
                files += [Path(dirpath) / f for f in sorted(filenames) if f.lower().endswith((".md", ".markdown"))]
    return files


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Classify docs into Diataxis types and check page structure.")
    p.add_argument("paths", nargs="*", help="Markdown files or folders")
    p.add_argument("--type", choices=TYPES, help="check every file as this type")
    p.add_argument("--fail-on", choices=["info", "warning", "error"], default="error", help="default error")
    p.add_argument("--scaffold", choices=TYPES, help="print a page template for this type and exit")
    p.add_argument("--title", default="Page title", help="title for --scaffold")
    p.add_argument("--json", action="store_true", help="print JSON")
    args = p.parse_args(argv)
    if args.scaffold:
        t = args.title.strip()
        tl = re.sub(r"^how to\s+", "", t, flags=re.I)
        print(TEMPLATES[args.scaffold].format(title=t, title_lower=tl[:1].lower() + tl[1:]), end="")
        return 0
    if not args.paths:
        p.error("give at least one path (or use --scaffold)")
    missing = [x for x in args.paths if not Path(x).exists()]
    if missing:
        print(f"error: not found: {', '.join(missing)}", file=sys.stderr)
        return 2
    order = {"info": 0, "warning": 1, "error": 2}
    results = []
    for f in find_files([Path(x) for x in args.paths]):
        a = analyse(f.read_text(encoding="utf-8", errors="replace"))
        doc_type = args.type or a["declared"] or a["inferred"]
        findings = (
            check(a, doc_type)
            if doc_type
            else [
                {
                    "severity": "warning",
                    "check": "unclassified",
                    "message": "no clear type; declare 'diataxis:' in front matter",
                }
            ]
        )
        results.append(
            {
                "file": str(f),
                "title": a["title"],
                "type": doc_type,
                "source": "option" if args.type else "front matter" if a["declared"] else "inferred",
                "runner_up": a["runner_up"],
                "scores": a["scores"],
                "findings": findings,
            }
        )
    failing = sum(1 for r in results for x in r["findings"] if order[x["severity"]] >= order[args.fail_on])
    coverage = {t: sum(1 for r in results if r["type"] == t) for t in TYPES}
    if args.json:
        print(json.dumps({"files": results, "coverage": coverage, "failing": failing}, indent=2))
    else:
        for r in results:
            print(f"{r['file']}: {r['type'] or 'unclassified'} ({r['source']})")
            for x in r["findings"]:
                print(f"  {x['severity'].upper():7} {x['check']}: {x['message']}")
        print("\ncoverage: " + ", ".join(f"{t} {n}" for t, n in coverage.items()))
        empty = [t for t, n in coverage.items() if n == 0]
        if empty and len(results) > 3:
            print(f"missing types: {', '.join(empty)}")
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
