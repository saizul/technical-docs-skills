#!/usr/bin/env python3
"""Score a README.md from 0 to 100 against a checklist of what readers look for.

Each check has a weight; the report lists what passed, what is missing and how to fix it.
Read-only and offline.

Exit codes: 0 = score >= --min-score, 1 = below it, 2 = error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})\s*([^\s`]*)")
HEADING_RE = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
PLACEHOLDER_RE = re.compile(
    r"lorem ipsum|\bTODO\b|\bTBD\b|\bFIXME\b|your[-_ ]project[-_ ]name|project[-_ ]title|<your[-_ ][a-z -]+>|"
    r"\bXXX\b|coming soon",
    re.I,
)
BADGE_RE = re.compile(
    r"!\[[^\]]*\]\([^)]*(shields\.io|badge|/workflows/|codecov|badgen|travis-ci|circleci)[^)]*\)", re.I
)

SECTION_PATTERNS = {
    "install": r"install|installation|getting started|setup|set up|quick ?start|requirements",
    "usage": r"usage|examples?|quick ?start|getting started|how to use|tutorial|demo",
    "license": r"licen[cs]e",
    "contributing": r"contribut|development|hacking",
    "support": r"support|help|faq|troubleshoot|questions|community|contact",
}


def parse(text: str) -> dict:
    lines = text.splitlines()
    headings: list[tuple[int, int, str]] = []  # (line, level, text)
    code_blocks: list[tuple[int, str]] = []  # (line, info)
    prose: list[tuple[int, str]] = []
    fence = None
    for no, line in enumerate(lines, 1):
        m = FENCE_RE.match(line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2):
                fence = None
            continue
        if m:
            fence = m.group(1)
            code_blocks.append((no, m.group(2)))
            continue
        h = HEADING_RE.match(line)
        if h:
            headings.append((no, len(h.group(1)), h.group(2)))
            continue
        if re.match(r"^\s*<h([1-6])[^>]*>(.*?)</h\1>", line, re.I):
            hm = re.match(r"^\s*<h([1-6])[^>]*>(.*?)</h\1>", line, re.I)
            headings.append((no, int(hm.group(1)), re.sub(r"<[^>]+>", "", hm.group(2))))
            continue
        if no > 1 and re.match(r"^ {0,3}=+\s*$", line) and lines[no - 2].strip():
            if prose and prose[-1][0] == no - 1:
                prose.pop()
            headings.append((no - 1, 1, lines[no - 2].strip()))
            continue
        if no > 1 and re.match(r"^ {0,3}-{2,}\s*$", line) and lines[no - 2].strip() and prose:
            if prose[-1][0] == no - 1:
                prose.pop()
            headings.append((no - 1, 2, lines[no - 2].strip()))
            continue
        prose.append((no, line))
    return {"lines": lines, "headings": headings, "code_blocks": code_blocks, "prose": prose}


def has_section(headings, key: str) -> bool:
    pat = re.compile(SECTION_PATTERNS[key], re.I)
    return any(pat.search(h[2]) for h in headings)


def description_paragraph(doc: dict) -> str:
    """First real paragraph before the second heading (badges, images and HTML ignored)."""
    headings = doc["headings"]
    limit = headings[1][0] if len(headings) > 1 else len(doc["lines"]) + 1
    para: list[str] = []
    for no, line in doc["prose"]:
        if no >= limit:
            break
        s = line.strip()
        cleaned = re.sub(r"\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)|!\[[^\]]*\]\([^)]*\)|<[^>]+>", "", s).strip()
        if not cleaned:
            if para:
                break
            continue
        if cleaned.startswith(("|", ">")) and not para:
            if cleaned.startswith(">"):
                para.append(cleaned.lstrip("> "))
            continue
        para.append(cleaned)
    return " ".join(para)


def score(text: str) -> dict:
    doc = parse(text)
    headings = doc["headings"]
    n_lines = len(doc["lines"])
    checks: list[dict] = []

    def add(cid: str, weight: int, passed: bool, title: str, fix: str, partial: float | None = None) -> None:
        got = weight if passed else int(round(weight * (partial or 0)))
        checks.append({"id": cid, "weight": weight, "points": got, "passed": passed, "title": title, "fix": fix})

    first_heading = headings[0] if headings else None
    add(
        "title",
        10,
        bool(first_heading and first_heading[1] == 1),
        "Starts with a single H1 project title",
        "Start the file with '# Project name'.",
    )
    desc = description_paragraph(doc)
    add(
        "description",
        10,
        len(desc) >= 40,
        "One-paragraph description near the top (what it is, who it is for)",
        "Add 1-3 sentences under the title: what it does, for whom, and why it is different.",
        partial=0.5 if desc else 0,
    )
    add(
        "install",
        15,
        has_section(headings, "install"),
        "Installation / getting started section",
        "Add '## Installation' with the exact command(s), e.g. 'pip install x' or 'npm i x'.",
    )
    add(
        "usage",
        15,
        has_section(headings, "usage"),
        "Usage or examples section",
        "Add '## Usage' with the smallest working example and its output.",
    )
    add(
        "code-example",
        5,
        bool(doc["code_blocks"]),
        "At least one fenced code example",
        "Show a copy-pasteable command or code sample in a fenced block.",
    )
    tagged = [c for c in doc["code_blocks"] if c[1]]
    add(
        "code-language",
        5,
        bool(doc["code_blocks"]) and len(tagged) == len(doc["code_blocks"]),
        "Every code block names its language (```bash, ```python)",
        "Add a language after the opening fence so it is highlighted and testable.",
        partial=(len(tagged) / len(doc["code_blocks"])) if doc["code_blocks"] else 0,
    )
    lic = has_section(headings, "license") or re.search(r"\]\((\./)?LICEN[CS]E", text) is not None
    add(
        "license",
        10,
        lic,
        "License section or link to LICENSE",
        "Add '## License' naming the license and linking LICENSE.",
    )
    contrib = has_section(headings, "contributing") or "CONTRIBUTING" in text
    add(
        "contributing",
        5,
        contrib,
        "Contributing section or link to CONTRIBUTING.md",
        "Add '## Contributing' with how to set up, test and open a pull request.",
    )
    add(
        "support",
        5,
        has_section(headings, "support") or re.search(r"/issues|/discussions", text) is not None,
        "Where to get help (issues, discussions, FAQ)",
        "Say where to ask questions and report bugs (link the issue tracker).",
    )
    add(
        "badges",
        5,
        BADGE_RE.search(text) is not None,
        "Status badges (CI, version, license)",
        "Add CI / release / license badges under the title.",
    )
    needs_toc = n_lines > 150 and len(headings) > 8
    has_toc = bool(re.search(r"table of contents|^#+\s*contents\b", text, re.I | re.M)) or (
        len(re.findall(r"^\s*[-*]\s+\[[^\]]+\]\(#", text, re.M)) >= 4
    )
    add(
        "toc",
        5,
        (not needs_toc) or has_toc,
        "Table of contents for long READMEs (>150 lines)",
        "Add a short list of links to the main sections near the top.",
    )
    levels = [h[1] for h in headings]
    skipped = [
        f"line {headings[i][0]}: H{levels[i - 1]} -> H{levels[i]}"
        for i in range(1, len(levels))
        if levels[i] > levels[i - 1] + 1
    ]
    multiple_h1 = sum(1 for lv in levels if lv == 1) > 1
    add(
        "heading-structure",
        5,
        not skipped and not multiple_h1,
        "Heading levels do not skip (H2 -> H4) and there is only one H1",
        "Fix: " + ("; ".join(skipped[:3]) if skipped else "use one H1, then H2 for sections"),
    )
    placeholders = []
    for no, line in doc["prose"]:
        m = PLACEHOLDER_RE.search(line)
        if m:
            placeholders.append(f"line {no}: {m.group(0)}")
    add(
        "no-placeholders",
        5,
        not placeholders,
        "No placeholder text (TODO, lorem ipsum, <your-...>)",
        "Replace: " + "; ".join(placeholders[:3]) if placeholders else "",
    )
    total = sum(c["points"] for c in checks)
    grade = "A" if total >= 90 else "B" if total >= 75 else "C" if total >= 60 else "D" if total >= 40 else "F"
    words = len(re.findall(r"\w+", " ".join(line for _, line in doc["prose"])))
    return {
        "score": total,
        "grade": grade,
        "lines": n_lines,
        "words": words,
        "sections": [h[2] for h in headings if h[1] <= 2],
        "checks": checks,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Score a README from 0-100 and list what to fix.")
    p.add_argument("path", nargs="?", default="README.md", help="README file, or - for stdin (default README.md)")
    p.add_argument("--min-score", type=int, default=70, help="exit 1 below this score (default 70)")
    p.add_argument("--json", action="store_true", help="print JSON")
    args = p.parse_args(argv)
    try:
        text = sys.stdin.read() if args.path == "-" else Path(args.path).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    result = score(text)
    result["file"] = args.path
    result["min_score"] = args.min_score
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"README score: {result['score']}/100 (grade {result['grade']}) - {args.path}")
        print(f"{result['lines']} lines, {result['words']} words, sections: {', '.join(result['sections']) or '-'}\n")
        for c in result["checks"]:
            mark = "PASS" if c["passed"] else "MISS"
            print(f"{mark} {c['points']:>2}/{c['weight']:<2} {c['title']}")
            if not c["passed"] and c["fix"]:
                print(f"           fix: {c['fix']}")
    return 0 if result["score"] >= args.min_score else 1


if __name__ == "__main__":
    sys.exit(main())
