#!/usr/bin/env python3
"""Lint a CHANGELOG.md against Keep a Changelog 1.1.0 and cut releases from [Unreleased].

Modes:
  (default)            lint and report findings
  --suggest-bump       print the next SemVer version implied by the [Unreleased] entries
  --release VERSION    move [Unreleased] entries under VERSION (or 'auto'); prints the new
                       file to stdout, or rewrites it with --write

Exit codes: 0 = ok, 1 = findings at/above --fail-on (or release refused), 2 = usage error.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

SECTION_TYPES = ["Added", "Changed", "Deprecated", "Removed", "Fixed", "Security"]
SEMVER_RE = re.compile(
    r"^v?(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-((?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*))*))?(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)
RELEASE_RE = re.compile(
    r"^##\s+(?:\[(?P<bver>[^\]]+)\]|(?P<ver>[^\s\[\]]+))\s*(?:[-–—]\s*(?P<date>\S+))?\s*(?P<rest>.*)$"
)
LINK_DEF_RE = re.compile(r"^\[([^\]]+)\]:\s*(\S+)")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
SEVERITY_ORDER = {"info": 0, "warning": 1, "error": 2}


def semver_key(version: str):
    m = SEMVER_RE.match(version)
    if not m:
        return None
    major, minor, patch, pre = int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)
    pre_key: tuple = ()
    if pre:
        pre_key = tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split("."))
    return (major, minor, patch, 0 if pre else 1, pre_key)


def parse(text: str) -> dict:
    lines = text.splitlines()
    doc = {"title": None, "releases": [], "links": {}, "preamble_lines": 0}
    current = None
    section = None
    fence = None
    for no, line in enumerate(lines, 1):
        if FENCE_RE.match(line):
            fence = None if fence else line.strip()[:3]
            if current is not None and section is not None:
                section["lines"].append((no, line))
            continue
        if fence:
            if current is not None and section is not None:
                section["lines"].append((no, line))
            continue
        if line.startswith("# ") and doc["title"] is None and current is None:
            doc["title"] = (no, line[2:].strip())
            continue
        m = LINK_DEF_RE.match(line)
        if m:
            doc["links"][m.group(1).strip().lower()] = (no, m.group(2))
            continue
        if line.startswith("## "):
            rm = RELEASE_RE.match(line)
            version = (rm.group("bver") or rm.group("ver") or "").strip() if rm else line[3:].strip()
            current = {
                "line": no,
                "heading": line,
                "version": version,
                "bracketed": bool(rm and rm.group("bver")),
                "date": rm.group("date") if rm else None,
                "rest": (rm.group("rest") or "").strip() if rm else "",
                "sections": [],
                "loose": [],
            }
            doc["releases"].append(current)
            section = None
            continue
        if line.startswith("### ") and current is not None:
            section = {"line": no, "name": line[4:].strip(), "lines": []}
            current["sections"].append(section)
            continue
        if current is None:
            continue
        if section is not None:
            section["lines"].append((no, line))
        elif line.strip():
            current["loose"].append((no, line))
    return doc


def entries(section: dict) -> list[tuple[int, str]]:
    return [(no, ln) for no, ln in section["lines"] if re.match(r"^\s*[-*+]\s+\S", ln)]


def lint(text: str, today: dt.date | None = None) -> list[dict]:
    today = today or dt.date.today()
    doc = parse(text)
    out: list[dict] = []

    def add(sev: str, cid: str, line: int, msg: str) -> None:
        out.append({"severity": sev, "check": cid, "line": line, "message": msg})

    if not doc["title"]:
        add("warning", "title", 1, "missing '# Changelog' title")
    if "keepachangelog" not in text.lower():
        add("info", "format-note", 1, "say which format you follow (link https://keepachangelog.com/en/1.1.0/)")
    releases = doc["releases"]
    if not releases:
        add("error", "no-releases", 1, "no '## [version]' headings found")
        return out
    unreleased = [r for r in releases if r["version"].lower() == "unreleased"]
    if not unreleased:
        add(
            "warning",
            "unreleased-missing",
            releases[0]["line"],
            "add '## [Unreleased]' at the top for upcoming changes",
        )
    elif releases[0] is not unreleased[0]:
        add("error", "unreleased-position", unreleased[0]["line"], "[Unreleased] must be the first release section")
    if len(unreleased) > 1:
        add("error", "unreleased-duplicate", unreleased[1]["line"], "more than one [Unreleased] section")

    seen_versions: dict[str, int] = {}
    prev = None
    for rel in releases:
        ver, line = rel["version"], rel["line"]
        is_unrel = ver.lower() == "unreleased"
        if not is_unrel:
            key = semver_key(ver)
            if key is None:
                add("error", "version-format", line, f"'{ver}' is not a SemVer version (MAJOR.MINOR.PATCH)")
            norm = ver.lstrip("v")
            if norm in seen_versions:
                add("error", "version-duplicate", line, f"version {ver} already appears on line {seen_versions[norm]}")
            seen_versions[norm] = line
            if not rel["bracketed"]:
                add("warning", "version-brackets", line, f"write the version as [{ver}] so it can link to a diff")
            date = rel["date"]
            parsed_date = None
            if not date:
                add("error", "date-missing", line, f"{ver} has no release date ('## [{ver}] - YYYY-MM-DD')")
            else:
                try:
                    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
                        raise ValueError
                    parsed_date = dt.date.fromisoformat(date)
                except ValueError:
                    add("error", "date-format", line, f"date '{date}' is not ISO 8601 (YYYY-MM-DD)")
                if parsed_date and parsed_date > today:
                    add("warning", "date-future", line, f"date {date} is in the future")
            if rel["rest"] and rel["rest"].upper() != "[YANKED]":
                add("warning", "heading-extra", line, f"unexpected text after the date: '{rel['rest']}'")
            if prev is not None and key is not None and prev["key"] is not None:
                if key > prev["key"]:
                    add("error", "version-order", line, f"{ver} should come before {prev['version']} (newest first)")
                if parsed_date and prev["date"] and parsed_date > prev["date"]:
                    add("error", "date-order", line, f"{ver} is dated after the newer {prev['version']}")
            prev = {"key": key, "version": ver, "date": parsed_date}
            if bool(rel["bracketed"]) and ver.lower() not in doc["links"]:
                add("warning", "link-missing", line, f"no link reference '[{ver}]: <url>' at the bottom")
        elif rel["bracketed"] and "unreleased" not in doc["links"]:
            add("info", "link-missing", line, "add '[Unreleased]: <repo>/compare/vX.Y.Z...HEAD' at the bottom")

        names_seen: dict[str, int] = {}
        total_entries = 0
        for sec in rel["sections"]:
            name = sec["name"]
            canon = name.capitalize()
            if canon not in SECTION_TYPES:
                add(
                    "error",
                    "section-type",
                    sec["line"],
                    f"'### {name}' is not a Keep a Changelog type ({', '.join(SECTION_TYPES)})",
                )
            elif name != canon:
                add("warning", "section-case", sec["line"], f"write '### {canon}'")
            if canon in names_seen:
                add("error", "section-duplicate", sec["line"], f"'### {canon}' appears twice in {ver}")
            names_seen[canon] = sec["line"]
            ents = entries(sec)
            total_entries += len(ents)
            if not ents:
                add("warning", "section-empty", sec["line"], f"'### {name}' in {ver} has no entries; remove it")
            prose = [
                (no, ln)
                for no, ln in sec["lines"]
                if ln.strip() and not re.match(r"^\s*([-*+]\s|\s{2,}\S|```|~~~|<!--)", ln) and not ln.startswith("  ")
            ]
            for no, _ln in prose[:1]:
                add("warning", "entry-format", no, "write each change as a '- ' list item")
        if rel["loose"]:
            bullets = [x for x in rel["loose"] if re.match(r"^\s*[-*+]\s", x[1])]
            if bullets:
                add(
                    "warning",
                    "uncategorized",
                    bullets[0][0],
                    f"{len(bullets)} entr{'y' if len(bullets) == 1 else 'ies'} in {ver} not under a '### Type' heading",
                )
                total_entries += len(bullets)
        if not is_unrel and total_entries == 0 and rel["rest"].upper() != "[YANKED]":
            add("warning", "release-empty", line, f"{ver} lists no changes")

    known = {r["version"].lower() for r in releases}
    for ref, (line, _url) in doc["links"].items():
        if ref not in known and semver_key(ref) is not None:
            add("warning", "link-orphan", line, f"link reference [{ref}] has no release section")
    out.sort(key=lambda f: (f["line"], -SEVERITY_ORDER[f["severity"]]))
    return out


def latest_version(doc: dict) -> str | None:
    versions = [r["version"] for r in doc["releases"] if semver_key(r["version"])]
    return max(versions, key=semver_key) if versions else None


def suggest_bump(text: str) -> dict:
    doc = parse(text)
    unrel = next((r for r in doc["releases"] if r["version"].lower() == "unreleased"), None)
    latest = latest_version(doc)
    if unrel is None:
        return {"latest": latest, "next": None, "bump": None, "reason": "no [Unreleased] section"}
    types = {s["name"].capitalize() for s in unrel["sections"] if entries(s)}
    body = "\n".join(ln for s in unrel["sections"] for _, ln in s["lines"]) + "\n".join(ln for _, ln in unrel["loose"])
    if not types and not unrel["loose"]:
        return {"latest": latest, "next": None, "bump": None, "reason": "[Unreleased] has no entries"}
    if "Removed" in types or re.search(r"\bBREAKING\b", body):
        bump, reason = "major", "Removed section or BREAKING entry"
    elif types & {"Added", "Deprecated"}:
        bump, reason = "minor", "Added or Deprecated entries"
    else:
        bump, reason = "patch", "only Changed/Fixed/Security entries"
    base = latest or "0.0.0"
    m = SEMVER_RE.match(base)
    major, minor, patch = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if bump == "major" and major == 0:
        bump, reason = "minor", reason + " (0.x: breaking changes bump MINOR)"
    if bump == "major":
        nxt = f"{major + 1}.0.0"
    elif bump == "minor":
        nxt = f"{major}.{minor + 1}.0"
    else:
        nxt = f"{major}.{minor}.{patch + 1}"
    return {"latest": latest, "next": nxt, "bump": bump, "reason": reason}


def release(text: str, version: str, date: str) -> tuple[str, list[str]]:
    """Return (new_text, notes). Raises ValueError when the release cannot be cut."""
    doc = parse(text)
    notes: list[str] = []
    if version == "auto":
        s = suggest_bump(text)
        if not s["next"]:
            raise ValueError(s["reason"])
        version = s["next"]
        notes.append(f"auto version {version} ({s['bump']}: {s['reason']})")
    version = version.lstrip("v")
    if semver_key(version) is None:
        raise ValueError(f"'{version}' is not a SemVer version")
    latest = latest_version(doc)
    if latest and semver_key(version) <= semver_key(latest):
        raise ValueError(f"{version} is not newer than the latest release {latest}")
    unrel = next((r for r in doc["releases"] if r["version"].lower() == "unreleased"), None)
    if unrel is None:
        raise ValueError("no [Unreleased] section to release")
    if not any(entries(s) for s in unrel["sections"]) and not unrel["loose"]:
        raise ValueError("[Unreleased] has no entries")
    lines = text.splitlines()
    idx = unrel["line"] - 1
    lines[idx : idx + 1] = ["## [Unreleased]", "", f"## [{version}] - {date}"]
    # drop empty sections from the new release block
    links = doc["links"]
    unrel_link = links.get("unreleased")
    if unrel_link:
        url = unrel_link[1]
        m = re.match(r"^(.*?/compare/)(v?)([^.\s][^\s]*?)\.\.\.(HEAD|main|master)$", url)
        if m:
            base, prefix, prev_tag = m.group(1), m.group(2), m.group(3)
            new_unrel = f"[Unreleased]: {base}{prefix}{version}...{m.group(4)}"
            new_ver = f"[{version}]: {base}{prefix}{prev_tag}...{prefix}{version}"
            for i, ln in enumerate(lines):
                if LINK_DEF_RE.match(ln) and ln.lower().startswith("[unreleased]:"):
                    lines[i : i + 1] = [new_unrel, new_ver]
                    break
            notes.append("updated compare links")
        else:
            notes.append("could not infer the compare-link pattern; add the version link by hand")
    else:
        notes.append("no [Unreleased] link reference; add version links by hand")
    return "\n".join(lines) + ("\n" if text.endswith("\n") else ""), notes


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Lint a Keep a Changelog file and cut releases from [Unreleased].")
    p.add_argument("path", nargs="?", default="CHANGELOG.md", help="changelog file (default CHANGELOG.md)")
    p.add_argument("--fail-on", choices=["info", "warning", "error"], default="error", help="default: error")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.add_argument("--suggest-bump", action="store_true", help="print the next version implied by [Unreleased]")
    p.add_argument("--release", metavar="VERSION", help="cut a release: X.Y.Z or 'auto'")
    p.add_argument("--date", help="release date (default: today, YYYY-MM-DD)")
    p.add_argument("--write", action="store_true", help="with --release: rewrite the file instead of printing it")
    p.add_argument("--today", help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    path = Path(args.path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()

    if args.suggest_bump:
        s = suggest_bump(text)
        if args.json:
            print(json.dumps(s, indent=2))
        else:
            print(f"latest: {s['latest'] or '-'}  next: {s['next'] or '-'}  ({s['bump'] or 'none'}: {s['reason']})")
        return 0 if s["next"] else 1

    if args.release:
        date = args.date or today.isoformat()
        try:
            dt.date.fromisoformat(date)
        except ValueError:
            print(f"error: --date '{date}' is not YYYY-MM-DD", file=sys.stderr)
            return 2
        try:
            new_text, notes = release(text, args.release, date)
        except ValueError as exc:
            print(f"release refused: {exc}", file=sys.stderr)
            return 1
        if args.write:
            path.write_text(new_text, encoding="utf-8")
            print(f"wrote {path}", file=sys.stderr)
        elif args.json:
            print(json.dumps({"notes": notes, "text": new_text}, indent=2))
        else:
            sys.stdout.write(new_text)
        for n in notes:
            print(f"note: {n}", file=sys.stderr)
        return 0

    findings = lint(text, today)
    threshold = SEVERITY_ORDER[args.fail_on]
    failing = [f for f in findings if SEVERITY_ORDER[f["severity"]] >= threshold]
    if args.json:
        print(json.dumps({"file": str(path), "findings": findings, "failing": len(failing)}, indent=2))
    else:
        for f in findings:
            print(f"{path}:{f['line']}: {f['severity'].upper():7} {f['check']}: {f['message']}")
        counts = {s: sum(1 for f in findings if f["severity"] == s) for s in ("error", "warning", "info")}
        print(f"\n{counts['error']} error(s), {counts['warning']} warning(s), {counts['info']} info")
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
