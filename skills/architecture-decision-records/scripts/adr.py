#!/usr/bin/env python3
"""Create, index and lint Architecture Decision Records (ADRs) in a folder of Markdown files.

Subcommands:
  new TITLE   create NNNN-title.md from a template (prints it; --write creates the file)
  index       build a Markdown table of all ADRs (prints it; --write updates the index file
              between <!-- adrlog --> and <!-- adrlogstop --> markers, or creates it)
  lint        check numbering, titles, status, dates, sections and supersede links

Works with Michael Nygard style (## Status section) and MADR (YAML front matter `status:`).

Exit codes: 0 = ok, 1 = findings (lint) or refused, 2 = usage error.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

FILE_RE = re.compile(r"^(\d{3,5})-([a-z0-9]+(?:-[a-z0-9]+)*)\.md$")
STATUSES = ["proposed", "accepted", "rejected", "deprecated", "superseded"]
INDEX_START = "<!-- adrlog -->"
INDEX_END = "<!-- adrlogstop -->"
INDEX_NAMES = ("README.md", "index.md")
TEMPLATES = {
    "nygard": """# {number}. {title}

Date: {date}

## Status

{status}

## Context

What is the issue that motivates this decision? Describe the forces at play (technical,
organisational, cost, time) neutrally.

## Decision

We will ...

## Consequences

What becomes easier or harder because of this decision? Include risks and follow-up work.
""",
    "madr": """---
status: {status_lower}
date: {date}
deciders: []
---

# {title}

## Context and Problem Statement

Describe the context and the question to answer in two or three sentences.

## Decision Drivers

- driver 1
- driver 2

## Considered Options

- Option 1
- Option 2

## Decision Outcome

Chosen option: "Option 1", because ...

### Consequences

- Good, because ...
- Bad, because ...

## Pros and Cons of the Options

### Option 1

- Good, because ...
- Bad, because ...

### Option 2

- Good, because ...
- Bad, because ...
""",
}
REQUIRED = {
    "nygard": [("context",), ("decision",), ("consequences",)],
    "madr": [("context",), ("considered options", "options"), ("decision outcome", "decision")],
}


def slugify(title: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return re.sub(r"-{2,}", "-", s)[:60].rstrip("-") or "decision"


def parse_adr(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    info: dict = {"file": path.name, "path": str(path), "title": None, "status": None, "date": None}
    fm: dict[str, str] = {}
    body = text
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            for line in text[4:end].splitlines():
                m = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
                if m:
                    fm[m.group(1).lower()] = m.group(2).strip().strip("\"'")
            body = text[end + 4 :]
    info["style"] = "madr" if fm else "nygard"
    m = FILE_RE.match(path.name)
    info["number"] = int(m.group(1)) if m else None
    h1 = re.search(r"^#\s+(.+?)\s*$", body, re.M)
    if h1:
        title = h1.group(1)
        title = re.sub(r"^(ADR[-\s]?)?\d+[.:]?\s*[-:]?\s*", "", title, flags=re.I).strip()
        info["title"] = title
    info["status"] = fm.get("status")
    info["date"] = fm.get("date")
    status_sec = re.search(r"^##\s+Status\s*\n+(.+?)(?=\n##\s|\Z)", body, re.M | re.S | re.I)
    if not info["status"] and status_sec:
        info["status"] = status_sec.group(1).strip().splitlines()[0].strip()
    if not info["status"]:
        sm = re.search(r"^\*{0,2}Status\*{0,2}:\s*\*{0,2}(.+?)\*{0,2}\s*$", body, re.M | re.I)
        if sm:
            info["status"] = sm.group(1).strip()
    if not info["date"]:
        dm = re.search(r"^\*{0,2}Date\*{0,2}:\s*\*{0,2}\s*(\S+?)\*{0,2}\s*$", body, re.M | re.I)
        if dm:
            info["date"] = dm.group(1)
    info["headings"] = [h.strip().lower() for h in re.findall(r"^#{2,3}\s+(.+?)\s*$", body, re.M)]
    info["links"] = re.findall(r"\]\(\.?/?(\d{3,5}-[^)#\s]+\.md)", text)
    info["status_word"] = (info["status"] or "").split()[0].strip(".,*").lower() if info["status"] else None
    return info


def list_adrs(folder: Path) -> list[dict]:
    return [parse_adr(p) for p in sorted(folder.glob("*.md")) if p.name not in INDEX_NAMES and re.match(r"^\d", p.name)]


def next_number(adrs: list[dict]) -> int:
    nums = [a["number"] for a in adrs if a["number"] is not None]
    return max(nums) + 1 if nums else 1


def width_of(adrs: list[dict]) -> int:
    for a in adrs:
        m = FILE_RE.match(a["file"])
        if m:
            return len(m.group(1))
    return 4


def cmd_new(args) -> int:
    folder: Path = args.dir
    adrs = list_adrs(folder) if folder.is_dir() else []
    num = next_number(adrs)
    width = width_of(adrs)
    date = args.date or dt.date.today().isoformat()
    status = args.status.capitalize()
    supersedes = None
    if args.supersedes is not None:
        supersedes = next((a for a in adrs if a["number"] == args.supersedes), None)
        if supersedes is None:
            print(f"error: ADR {args.supersedes} not found in {folder}", file=sys.stderr)
            return 1
    name = f"{num:0{width}d}-{slugify(args.title)}.md"
    content = TEMPLATES[args.template].format(
        number=num, title=args.title.strip(), date=date, status=status, status_lower=status.lower()
    )
    if supersedes:
        link = f"Supersedes [{supersedes['number']}. {supersedes['title']}]({supersedes['file']})"
        if args.template == "nygard":
            content = content.replace(f"## Status\n\n{status}\n", f"## Status\n\n{status}\n\n{link}\n")
        else:
            content = content.replace("## Context and Problem Statement", f"{link}\n\n## Context and Problem Statement")
    target = folder / name
    if not args.write:
        print(f"# would create {target}")
        if supersedes:
            print(f"# would mark {supersedes['file']} as superseded by {name}")
        print(content, end="")
        return 0
    folder.mkdir(parents=True, exist_ok=True)
    if target.exists():
        print(f"error: {target} exists", file=sys.stderr)
        return 1
    target.write_text(content, encoding="utf-8")
    print(f"created {target}")
    if supersedes:
        old = Path(supersedes["path"])
        text = old.read_text(encoding="utf-8")
        new_status = f"Superseded by [{num}. {args.title.strip()}]({name})"
        if supersedes["style"] == "madr":
            text = re.sub(r"^status:.*$", "status: superseded", text, count=1, flags=re.M)
            text = re.sub(r"^(#\s+.+\n)", r"\1\n" + new_status.replace("\\", "\\\\") + "\n", text, count=1, flags=re.M)
        else:
            text = re.sub(
                r"(^##\s+Status\s*\n+)(.+?)(?=\n\n|\n##|\Z)",
                lambda m: m.group(1) + new_status,
                text,
                count=1,
                flags=re.M | re.S | re.I,
            )
        old.write_text(text, encoding="utf-8")
        print(f"updated {old} (status: superseded)")
    return 0


def render_index(adrs: list[dict]) -> str:
    rows = ["| ADR | Title | Status | Date |", "| --- | --- | --- | --- |"]
    for a in sorted(adrs, key=lambda x: (x["number"] is None, x["number"] or 0, x["file"])):
        num = a["number"] if a["number"] is not None else "?"
        title = (a["title"] or a["file"]).replace("|", "\\|")
        status = (a["status"] or "-").replace("|", "\\|")
        rows.append(f"| {num} | [{title}]({a['file']}) | {status} | {a['date'] or '-'} |")
    return "\n".join(rows) + "\n"


def index_file(folder: Path) -> Path:
    for n in INDEX_NAMES:
        if (folder / n).exists():
            return folder / n
    return folder / INDEX_NAMES[0]


def updated_index_text(folder: Path, adrs: list[dict]) -> tuple[Path, str]:
    path = index_file(folder)
    table = render_index(adrs)
    block = f"{INDEX_START}\n\n{table}\n{INDEX_END}"
    if path.exists():
        text = path.read_text(encoding="utf-8")
        if INDEX_START in text and INDEX_END in text:
            a = text.index(INDEX_START)
            b = text.index(INDEX_END) + len(INDEX_END)
            return path, text[:a] + block + text[b:]
        return path, text.rstrip("\n") + "\n\n" + block + "\n"
    return path, f"# Architecture Decision Records\n\n{block}\n"


def cmd_index(args) -> int:
    folder: Path = args.dir
    if not folder.is_dir():
        print(f"error: {folder} is not a directory", file=sys.stderr)
        return 2
    adrs = list_adrs(folder)
    if args.json:
        print(json.dumps([{k: a[k] for k in ("number", "title", "status", "date", "file")} for a in adrs], indent=2))
        return 0
    if args.write:
        path, text = updated_index_text(folder, adrs)
        path.write_text(text, encoding="utf-8")
        print(f"wrote index of {len(adrs)} ADR(s) to {path}")
        return 0
    print(render_index(adrs), end="")
    return 0


def lint(folder: Path) -> list[dict]:
    adrs = list_adrs(folder)
    out: list[dict] = []

    def add(sev: str, cid: str, file: str, msg: str) -> None:
        out.append({"severity": sev, "check": cid, "file": file, "message": msg})

    for p in sorted(folder.glob("*.md")):
        if p.name in INDEX_NAMES or p.name.lower() == "template.md":
            continue
        if not FILE_RE.match(p.name):
            add("error", "filename", p.name, "name files NNNN-short-title.md (lowercase, hyphens)")
    by_num: dict[int, list[str]] = {}
    files = {a["file"] for a in adrs}
    for a in adrs:
        if a["number"] is not None:
            by_num.setdefault(a["number"], []).append(a["file"])
        if not a["title"]:
            add("error", "title", a["file"], "missing '# N. Title' heading")
        elif a["number"] is not None and slugify(a["title"]) != FILE_RE.match(a["file"]).group(2):
            if not set(FILE_RE.match(a["file"]).group(2).split("-")) <= set(slugify(a["title"]).split("-")):
                add("warning", "title-filename", a["file"], f"title '{a['title']}' does not match the file name")
        if not a["status"]:
            add("error", "status-missing", a["file"], "no status (## Status section or 'status:' front matter)")
        elif a["status_word"] not in STATUSES:
            add(
                "error",
                "status-value",
                a["file"],
                f"status '{a['status']}' is not one of {', '.join(s.capitalize() for s in STATUSES)}",
            )
        if a["date"]:
            try:
                dt.date.fromisoformat(a["date"])
            except ValueError:
                add("error", "date-format", a["file"], f"date '{a['date']}' is not YYYY-MM-DD")
        else:
            add("warning", "date-missing", a["file"], "no date ('Date: YYYY-MM-DD' or 'date:' front matter)")
        for group in REQUIRED[a["style"]]:
            if not any(any(h.startswith(g) for g in group) for h in a["headings"]):
                add("error", "section-missing", a["file"], f"missing '## {group[0].title()}' section")
        if a["status_word"] == "superseded":
            if not re.search(r"\]\(", a["status"] or "") and not a["links"]:
                add("error", "superseded-link", a["file"], "superseded ADRs must link to the ADR that replaces them")
        for link in a["links"]:
            if link not in files:
                add("error", "broken-link", a["file"], f"links to {link}, which does not exist")
    for num, names in sorted(by_num.items()):
        if len(names) > 1:
            add("error", "number-duplicate", names[1], f"number {num} used by {', '.join(names)}")
    nums = sorted(by_num)
    if nums:
        missing = sorted(set(range(nums[0], nums[-1] + 1)) - set(nums))
        if missing:
            add("info", "number-gap", "-", f"missing numbers: {', '.join(map(str, missing))}")
    idx = index_file(folder)
    if idx.exists():
        text = idx.read_text(encoding="utf-8")
        if INDEX_START in text and INDEX_END in text:
            _, expected = updated_index_text(folder, adrs)
            if expected != text:
                add("warning", "index-stale", idx.name, "index is out of date; run 'adr.py index --write'")
        else:
            missing_links = [a["file"] for a in adrs if a["file"] not in text]
            if missing_links:
                add("warning", "index-stale", idx.name, f"index does not link {', '.join(missing_links[:5])}")
    return out


def cmd_lint(args) -> int:
    folder: Path = args.dir
    if not folder.is_dir():
        print(f"error: {folder} is not a directory", file=sys.stderr)
        return 2
    findings = lint(folder)
    order = {"info": 0, "warning": 1, "error": 2}
    failing = [f for f in findings if order[f["severity"]] >= order[args.fail_on]]
    if args.json:
        print(json.dumps({"dir": str(folder), "findings": findings, "failing": len(failing)}, indent=2))
    else:
        for f in findings:
            print(f"{f['file']}: {f['severity'].upper():7} {f['check']}: {f['message']}")
        print(f"\n{len(list_adrs(folder))} ADR(s), {len(failing)} failing finding(s)")
    return 1 if failing else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Create, index and lint Architecture Decision Records.")
    p.add_argument("--dir", type=Path, default=Path("docs/adr"), help="ADR folder (default docs/adr)")
    sub = p.add_subparsers(dest="cmd", required=True)
    pn = sub.add_parser("new", help="create a new ADR from a template")
    pn.add_argument("title", help="decision title, e.g. 'Use PostgreSQL for orders'")
    pn.add_argument("--template", choices=sorted(TEMPLATES), default="nygard", help="default nygard")
    pn.add_argument("--status", choices=STATUSES, default="proposed", help="default proposed")
    pn.add_argument("--supersedes", type=int, metavar="N", help="number of the ADR this one replaces")
    pn.add_argument("--date", help="YYYY-MM-DD (default today)")
    pn.add_argument("--write", action="store_true", help="create the file (default: print only)")
    pi = sub.add_parser("index", help="print or write the ADR index table")
    pi.add_argument("--write", action="store_true", help="update README.md/index.md in the ADR folder")
    pi.add_argument("--json", action="store_true", help="print JSON")
    pl = sub.add_parser("lint", help="check ADR files")
    pl.add_argument("--fail-on", choices=["info", "warning", "error"], default="error", help="default error")
    pl.add_argument("--json", action="store_true", help="print JSON")
    args = p.parse_args(argv)
    if args.cmd == "new":
        if args.date:
            try:
                dt.date.fromisoformat(args.date)
            except ValueError:
                print("error: --date must be YYYY-MM-DD", file=sys.stderr)
                return 2
        return cmd_new(args)
    if args.cmd == "index":
        return cmd_index(args)
    return cmd_lint(args)


if __name__ == "__main__":
    sys.exit(main())
