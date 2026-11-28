#!/usr/bin/env python3
"""Prose style linter for Markdown docs: passive voice, long sentences, filler and wordy
phrases, jargon, non-inclusive terms and repeated words.

Skips front matter, fenced code, inline code, URLs, HTML and link destinations.
Disable in a file with HTML comments:
  <!-- style-lint-disable -->  ...  <!-- style-lint-enable -->
  <!-- style-lint-disable-next-line -->
  <!-- style-lint-disable passive-voice long-sentence -->  (only those rules)

Rules (severity): repeated-word (error), inclusive-language (warning), long-sentence
(warning), passive-voice, filler-word, wordy-phrase, future-tense (suggestion;
future-tense is off unless --enable future-tense).

Exit codes: 0 = nothing at/above --fail-on, 1 = findings, 2 = error.
"""

from __future__ import annotations

import argparse
import bisect
import json
import os
import re
import sys
from pathlib import Path

RULES = {
    "repeated-word": "error",
    "inclusive-language": "warning",
    "long-sentence": "warning",
    "passive-voice": "suggestion",
    "filler-word": "suggestion",
    "wordy-phrase": "suggestion",
    "future-tense": "suggestion",
}
DEFAULT_OFF = {"future-tense"}
LEVELS = {"suggestion": 0, "warning": 1, "error": 2}

INCLUSIVE = {
    r"white-?list(?:ed|ing|s)?": "allowlist",
    r"black-?list(?:ed|ing|s)?": "denylist or blocklist",
    r"master/slave": "primary/replica, leader/follower",
    r"slaves?": "replica, follower, secondary",
    r"master(?!'s degree)": "primary, main, leader (keep it only for a literal name like a 'master' branch)",
    r"sanity[- ]check(?:s|ed|ing)?": "quick check, confidence check, smoke test",
    r"dummy (?:value|data|variable|object|file)s?": "placeholder, sample value",
    r"(?:hey |you )?guys": "everyone, folks, you all",
    r"man-?hours?": "person-hours, work hours",
    r"manpower": "staff, workforce, people",
    r"grandfather(?:ed|ing)?": "legacy, exempt",
    r"cripple[sd]?": "slow down, break, disable",
    r"crazy|insane(?:ly)?": "surprising, wild, very",
    r"blind spots?": "gap, oversight",
    r"native (?:feature|support)": "built-in feature or support",
    r"\bhe or she\b|\bhe/she\b|\bs/he\b": "they",
}
FILLER = {
    r"simply": "remove it (it implies the step is easy)",
    r"just": "remove it",
    r"easily": "remove it",
    r"obviously": "remove it",
    r"clearly": "remove it",
    r"of course": "remove it",
    r"basically": "remove it",
    r"actually": "remove it",
    r"really": "remove it",
    r"very": "remove it or use a stronger word",
    r"quite": "remove it",
    r"(?:it is )?easy(?: to)?": "describe the steps instead of judging them",
    r"straightforward": "remove it",
    r"needless to say": "remove it",
    r"it should be noted that": "remove it",
    r"please note that": "Note:",
}
WORDY = {
    r"utili[sz](?:e|es|ed|ing)": "use",
    r"utili[sz]ation": "use",
    r"leverag(?:e|es|ed|ing)": "use",
    r"facilitat(?:e|es|ed|ing)": "help, make possible",
    r"in order to": "to",
    r"prior to": "before",
    r"subsequent to": "after",
    r"in the event that": "if",
    r"at this point in time": "now",
    r"due to the fact that": "because",
    r"for the purpose of": "for, to",
    r"has the ability to|is able to": "can",
    r"a number of": "some, several, or the exact number",
    r"in addition to": "besides, and",
    r"functionality": "feature, function",
    r"commence[sd]?": "start",
    r"terminat(?:e|es|ed|ing)": "end, stop",
    r"e\.g\.": "for example",
    r"i\.e\.": "that is",
    r"etc\.": "list the items, or 'and so on'",
    r"via": "through, with, by (fine for 'via SSH' style names)",
}
IRREGULAR = (
    "arisen awoken been born borne beaten become begun bent bound bitten blown broken brought built burnt bought "
    "caught chosen come cut dealt done drawn driven drunk eaten fallen fed felt fought found fled flown forbidden "
    "forgotten forgiven frozen got gotten given gone grown hung had heard hidden hit held hurt kept known laid led "
    "left lent let lain lit lost made meant met paid put read ridden rung risen run said seen sought sold sent set "
    "shaken shown shut sung sunk sat slept slid spoken spent spun spread stood stolen stuck stung struck sworn swept "
    "swum taken taught torn told thought thrown understood woken worn won withdrawn written"
).split()
NOT_PASSIVE = {
    "need",
    "speed",
    "indeed",
    "interested",
    "excited",
    "tired",
    "bored",
    "worried",
    "pleased",
    "concerned",
    "advanced",
    "detailed",
    "complicated",
    "sophisticated",
    "experienced",
    "talented",
    "dedicated",
    "limited",
    "red",
    "bed",
    "shed",
    "embedded",
    "nested",
    "related",
    "outdated",
    "supposed",
    "aged",
    "naked",
    "wicked",
    "hundred",
    "kindred",
    "sacred",
    "rugged",
    "deprecated",
    "focused",
    "enabled",
    "disabled",
    "installed",
    "connected",
    "logged",
    "signed",
    "authenticated",
    "authorized",
    "located",
    "based",
    "done",
    "gone",
    "set",
    "read",
    "run",
    "cut",
    "hit",
    "put",
    "let",
    "had",
    "been",
}
BE = r"(?:am|is|are|was|were|be|been|being|isn't|aren't|wasn't|weren't)"
PASSIVE_RE = re.compile(
    rf"\b{BE}\s+(?:(?:not|also|then|now|always|never|often|usually|automatically|already|still|only|\w+ly)\s+)?"
    rf"(\w+ed|{'|'.join(IRREGULAR)})\b(?:\s+by\b)?",
    re.I,
)
FUTURE_RE = re.compile(r"\b(?:will|won't|shall)\s+(?:not\s+)?(?:be\s+)?\w+", re.I)
REPEATED_RE = re.compile(r"\b(\w+)\s+\1\b", re.I)
REPEATED_OK = {"that", "had", "is", "do", "very"}
WORD_RE = re.compile(r"[A-Za-z0-9][\w'’-]*")
SENT_SPLIT_RE = re.compile(r"(?<=[.!?])[\"')\]]*\s+(?=[\"'(\[]?[A-Z0-9`])")
ABBREV_RE = re.compile(r"\b(?:e\.g|i\.e|etc|vs|Mr|Ms|Dr|approx|incl|No|Fig)\.$", re.I)

FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
DIRECTIVE_RE = re.compile(r"<!--\s*style-lint-(disable-next-line|disable|enable)\b([^>]*?)-->")
LIST_RE = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+")
HEADING_RE = re.compile(r"^ {0,3}#{1,6}\s+")
MASKS = [
    re.compile(r"(`+).+?\1"),  # inline code
    re.compile(r"!\[[^\]]*\]\([^)]*\)"),  # images
    re.compile(r"(?<=\])\([^)]*\)"),  # link destinations
    re.compile(r"(?<=\])\[[^\]]*\]"),  # reference labels
    re.compile(r"<https?://[^>]+>|https?://\S+|www\.\S+"),
    re.compile(r"<[^>\n]+>"),  # html tags
    re.compile(r"\{[{%].*?[%}]\}"),  # template tags
]


def mask(line: str) -> str:
    for rx in MASKS:
        line = rx.sub(lambda m: " " * len(m.group(0)), line)
    return line.replace("[", " ").replace("]", " ").replace("*", " ").replace("_", " ")


def blocks_of(text: str):
    """Yield blocks: dict(kind, segments=[(line, col0, text)], disabled=set(rules) or {'*'})."""
    lines = text.splitlines()
    i = 0
    if lines and lines[0].strip() == "---":
        for j in range(1, len(lines)):
            if lines[j].strip() in ("---", "..."):
                i = j + 1
                break
    fence = None
    region_off: set[str] = set()
    next_off: set[str] | None = None
    block = None

    def flush():
        nonlocal block
        if block and block["segments"]:
            out.append(block)
        block = None

    out: list[dict] = []
    for idx in range(i, len(lines)):
        no = idx + 1
        raw = lines[idx]
        m = FENCE_RE.match(raw)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
                fence = None
            continue
        if m:
            flush()
            fence = m.group(1)
            continue
        line_off: set[str] = set()
        for d in DIRECTIVE_RE.finditer(raw):
            kind, rest = d.group(1), set(d.group(2).split()) or {"*"}
            if kind == "disable":
                region_off |= rest
            elif kind == "enable":
                region_off = set() if "*" in rest else region_off - rest
            else:
                next_off = rest
        if DIRECTIVE_RE.search(raw) and not DIRECTIVE_RE.sub("", raw).strip():
            continue
        if next_off is not None and raw.strip():
            line_off, next_off = next_off, None
        line = re.sub(r"<!--.*?-->", lambda x: " " * len(x.group(0)), raw)
        if not line.strip():
            flush()
            continue
        if re.match(r"^ {0,3}\[[^\]]+\]:\s", line):
            flush()
            continue
        off = region_off | line_off
        if HEADING_RE.match(line):
            flush()
            hm = HEADING_RE.match(line)
            out.append({"kind": "heading", "segments": [(no, hm.end(), mask(line[hm.end() :]))], "off": off})
            continue
        if line.lstrip().startswith("|"):
            flush()
            if not re.match(r"^\s*\|?[\s:|-]+\|?\s*$", line):
                out.append({"kind": "table", "segments": [(no, 0, mask(line.replace("|", " ")))], "off": off})
            continue
        lm = LIST_RE.match(line)
        bq = re.match(r"^\s*(>\s?)+", line)
        start = 0
        if bq:
            start = bq.end()
        if lm:
            flush()
            start = lm.end()
        if block is None:
            block = {"kind": "paragraph", "segments": [], "off": set()}
        block["off"] |= off
        block["segments"].append((no, start, mask(line[start:])))
    flush()
    return out


def join(block: dict) -> tuple[str, list[int], list[tuple[int, int]]]:
    parts, starts, locs = [], [], []
    pos = 0
    for line, col0, seg in block["segments"]:
        starts.append(pos)
        locs.append((line, col0))
        parts.append(seg)
        pos += len(seg) + 1
    return " ".join(parts), starts, locs


def lint_text(text: str, enabled: set[str], max_words: int, extra_terms: dict | None = None) -> list[dict]:
    findings: list[dict] = []
    extra_terms = extra_terms or {}
    for block in blocks_of(text):
        joined, starts, locs = join(block)
        off = block["off"]
        if "*" in off:
            continue

        def where(offset: int, starts=starts, locs=locs) -> tuple[int, int]:
            k = bisect.bisect_right(starts, offset) - 1
            line, col0 = locs[k]
            return line, col0 + (offset - starts[k]) + 1

        def add(rule: str, offset: int, match: str, message: str, block_off=off) -> None:
            if rule not in enabled or rule in block_off:
                return
            line, col = where(offset)
            findings.append(
                {
                    "line": line,
                    "column": col,
                    "rule": rule,
                    "severity": RULES.get(rule, "warning"),
                    "match": match.strip(),
                    "message": message,
                }
            )

        prose = block["kind"] == "paragraph"
        for m in REPEATED_RE.finditer(joined):
            if m.group(1).lower() not in REPEATED_OK and not m.group(1).isdigit():
                add("repeated-word", m.start(), m.group(0), f"repeated word '{m.group(1)}'")
        for pat, alt in INCLUSIVE.items():
            for m in re.finditer(rf"(?<![\w-]){pat}(?![\w-])", joined, re.I):
                add("inclusive-language", m.start(), m.group(0), f"'{m.group(0)}': consider {alt}")
        for term, alt in extra_terms.items():
            for m in re.finditer(rf"(?<![\w-]){re.escape(term)}(?![\w-])", joined, re.I):
                add("wordy-phrase", m.start(), m.group(0), f"'{m.group(0)}': use {alt}")
        if block["kind"] == "table":
            continue
        for pat, alt in WORDY.items():
            for m in re.finditer(rf"(?<![\w-]){pat}(?![\w-])", joined, re.I):
                add("wordy-phrase", m.start(), m.group(0), f"'{m.group(0)}': {alt}")
        if block["kind"] == "heading":
            continue
        for pat, alt in FILLER.items():
            for m in re.finditer(rf"(?<![\w-]){pat}(?![\w-])", joined, re.I):
                add("filler-word", m.start(), m.group(0), f"'{m.group(0)}': {alt}")
        for m in PASSIVE_RE.finditer(joined):
            if m.group(1).lower() in NOT_PASSIVE and not m.group(0).lower().endswith(" by"):
                continue
            add("passive-voice", m.start(), m.group(0), f"'{m.group(0)}' may be passive; name who does it")
        for m in FUTURE_RE.finditer(joined):
            add("future-tense", m.start(), m.group(0), f"'{m.group(0)}': prefer present tense")
        if prose:
            offset = 0
            pieces = SENT_SPLIT_RE.split(joined)
            merged: list[str] = []
            for piece in pieces:
                if merged and ABBREV_RE.search(merged[-1].rstrip()):
                    merged[-1] += " " + piece
                else:
                    merged.append(piece)
            for sent in merged:
                start = joined.find(sent.strip()[:20], offset) if sent.strip() else offset
                start = max(start, offset)
                offset = start + len(sent.strip())
                n = len(WORD_RE.findall(sent))
                if n > max_words:
                    add("long-sentence", start, sent[:40], f"sentence has {n} words (max {max_words}); split it")
    findings.sort(key=lambda f: (f["line"], f["column"]))
    return findings


def find_files(paths: list[Path]) -> list[Path]:
    files = []
    for p in paths:
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            for dirpath, dirnames, filenames in os.walk(p):
                dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d != "node_modules")
                files += [Path(dirpath) / f for f in sorted(filenames) if f.lower().endswith((".md", ".markdown"))]
    return files


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Lint Markdown prose: passive voice, long sentences, jargon, inclusive terms."
    )
    p.add_argument("paths", nargs="+", help="Markdown files or folders, or - for stdin")
    p.add_argument("--max-words", type=int, default=30, help="long-sentence threshold (default 30)")
    p.add_argument("--disable", default="", help="comma-separated rules to turn off")
    p.add_argument("--enable", default="", help="comma-separated rules to turn on (e.g. future-tense)")
    p.add_argument("--only", default="", help="comma-separated rules to run exclusively")
    p.add_argument("--config", type=Path, help='JSON: {"disable": [], "enable": [], "max_words": 30, "terms": {}}')
    p.add_argument("--fail-on", choices=list(LEVELS), default="warning", help="default warning")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.add_argument("--list-rules", action="store_true", help="print rules and exit")
    args = p.parse_args(argv)
    if args.list_rules:
        for r, sev in RULES.items():
            print(f"{r:20} {sev}{' (off by default)' if r in DEFAULT_OFF else ''}")
        return 0
    cfg: dict = {}
    if args.config:
        try:
            cfg = json.loads(args.config.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"error: config: {exc}", file=sys.stderr)
            return 2
    enabled = set(RULES) - DEFAULT_OFF
    enabled |= set(cfg.get("enable", [])) | {r for r in args.enable.split(",") if r}
    enabled -= set(cfg.get("disable", [])) | {r for r in args.disable.split(",") if r}
    if args.only:
        enabled = {r for r in args.only.split(",") if r}
    unknown = enabled - set(RULES)
    if unknown:
        print(f"error: unknown rule(s): {', '.join(sorted(unknown))}", file=sys.stderr)
        return 2
    max_words = int(cfg.get("max_words", args.max_words)) if args.max_words == 30 else args.max_words
    terms = cfg.get("terms", {})

    results: list[dict] = []
    if args.paths == ["-"]:
        sources = [("-", sys.stdin.read())]
    else:
        missing = [x for x in args.paths if not Path(x).exists()]
        if missing:
            print(f"error: not found: {', '.join(missing)}", file=sys.stderr)
            return 2
        sources = [(str(f), f.read_text(encoding="utf-8", errors="replace")) for f in find_files(map(Path, args.paths))]
    for name, text in sources:
        for f in lint_text(text, enabled, max_words, terms):
            results.append({"file": name, **f})
    threshold = LEVELS[args.fail_on]
    failing = [f for f in results if LEVELS[f["severity"]] >= threshold]
    if args.json:
        print(json.dumps({"files": len(sources), "findings": results, "failing": len(failing)}, indent=2))
    else:
        for f in results:
            print(f"{f['file']}:{f['line']}:{f['column']}: {f['severity']:10} {f['rule']}: {f['message']}")
        by = {s: sum(1 for f in results if f["severity"] == s) for s in LEVELS}
        print(
            f"\n{len(sources)} file(s): {by['error']} error(s), {by['warning']} warning(s), "
            f"{by['suggestion']} suggestion(s)"
        )
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
