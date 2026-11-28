#!/usr/bin/env python3
"""Check links in Markdown files: relative paths, heading anchors and reference links.

Offline by default. External http(s) links are only requested with --external.

Checks:
  missing-file          relative link or image points to a file that does not exist
  case-mismatch         file exists but with different letter case (breaks on Linux/GitHub)
  missing-anchor        #fragment does not match any heading or id in the target file
  undefined-reference   [text][ref] uses a reference that is never defined
  unused-reference      [ref]: url is defined but never used (warning)
  empty-link            [text]() with no destination
  external-broken       --external: HTTP status >= 400
  external-error        --external: DNS, TLS, timeout or connection error

Exit codes: 0 = no errors, 1 = broken links found, 2 = usage error.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import difflib
import fnmatch
import json
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

MD_SUFFIXES = {".md", ".markdown", ".mdx"}
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".tox", "site-packages", "dist", "build"}
FENCE_RE = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$")
INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
DEST = r"<([^>\n]*)>|([^\s()<>]*(?:\([^\s()]*\)[^\s()<>]*)*)"
TITLE = r"(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?"
INLINE_LINK_RE = re.compile(r"(!?)\[((?:[^\[\]]|\[[^\[\]]*\])*)\]\(\s*(?:" + DEST + r")" + TITLE + r"\s*\)")
REF_LINK_RE = re.compile(r"!?\[((?:[^\[\]]|\[[^\[\]]*\])+)\]\[([^\[\]]*)\]")
SHORTCUT_RE = re.compile(r"(?<![\]\\])\[([^\[\]]+)\](?![\[(:])")
REF_DEF_RE = re.compile(r"^ {0,3}\[([^\]]+)\]:\s*(?:<([^>]*)>|(\S+))")
HTML_LINK_RE = re.compile(r"<(?:a|img|source)\b[^>]*?\s(?:href|src)\s*=\s*[\"']([^\"']*)[\"']", re.I)
HTML_ID_RE = re.compile(r"<[a-z][^>]*?\s(?:id|name)\s*=\s*[\"']([^\"']+)[\"']", re.I)
ATX_RE = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
SETEXT_RE = re.compile(r"^ {0,3}(=+|-+)\s*$")
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
SEVERITY = {"unused-reference": "warning"}


def slugify(text: str) -> str:
    """GitHub-style heading anchor."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)  # links -> text
    text = re.sub(r"<[^>]+>", "", text)  # HTML tags
    text = text.replace("`", "").replace("*", "")
    text = text.strip().lower()
    out = []
    for ch in text:
        if ch in (" ", "-"):
            out.append("-")
        elif ch == "_" or ch.isalnum() or unicodedata.category(ch).startswith("M"):
            out.append(ch)
    return "".join(out)


def mask_inline_code(line: str) -> str:
    return INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), line)


def prose_lines(text: str, mask_code: bool = True):
    """Yield (line_number, line) outside fenced code blocks, with inline code and comments masked."""
    text = HTML_COMMENT_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
    fence = None
    for no, line in enumerate(text.splitlines(), 1):
        m = FENCE_RE.match(line)
        if fence:
            if m and m.group(2)[0] == fence[0] and len(m.group(2)) >= len(fence) and not m.group(3).strip():
                fence = None
            continue
        if m and not (m.group(2)[0] == "`" and "`" in m.group(3)):
            fence = m.group(2)
            continue
        yield no, mask_inline_code(line) if mask_code else line


def anchors_of(text: str) -> set[str]:
    anchors: set[str] = set()
    counts: dict[str, int] = {}
    prev = ""
    for _, line in prose_lines(text, mask_code=False):
        heading = None
        m = ATX_RE.match(line)
        if m:
            heading = m.group(2)
        elif SETEXT_RE.match(line) and prev.strip() and not prev.lstrip().startswith(("-", "*", "|", ">")):
            heading = prev.strip()
        if heading is not None:
            slug = slugify(heading)
            n = counts.get(slug, 0)
            counts[slug] = n + 1
            anchors.add(slug if n == 0 else f"{slug}-{n}")
        anchors.update(HTML_ID_RE.findall(line))
        prev = line
    # raw HTML ids inside the original text (e.g. in comments-free html blocks)
    anchors.update(HTML_ID_RE.findall(text))
    return anchors


def extract(text: str):
    """Return (links, ref_uses, ref_defs). links: list of (line, col, dest, is_image)."""
    links, uses, defs = [], [], {}
    for no, line in prose_lines(text):
        m = REF_DEF_RE.match(line)
        if m:
            defs[m.group(1).strip().lower()] = (no, m.group(2) if m.group(2) is not None else m.group(3))
            continue
        for lm in INLINE_LINK_RE.finditer(line):
            dest = lm.group(3) if lm.group(3) is not None else lm.group(4)
            links.append((no, lm.start() + 1, dest or "", lm.group(1) == "!"))
            # nested image inside link text, e.g. [![badge](img)](url)
            for inner in INLINE_LINK_RE.finditer(lm.group(2)):
                d = inner.group(3) if inner.group(3) is not None else inner.group(4)
                links.append((no, lm.start() + 2 + inner.start(), d or "", True))
        stripped = INLINE_LINK_RE.sub(lambda x: " " * len(x.group(0)), line)
        for rm in REF_LINK_RE.finditer(stripped):
            ref = (rm.group(2) or rm.group(1)).strip().lower()
            uses.append((no, rm.start() + 1, ref, True))
        stripped2 = REF_LINK_RE.sub(lambda x: " " * len(x.group(0)), stripped)
        for sm in SHORTCUT_RE.finditer(stripped2):
            uses.append((no, sm.start() + 1, sm.group(1).strip().lower(), False))
        for hm in HTML_LINK_RE.finditer(line):
            links.append((no, hm.start() + 1, hm.group(1), False))
    return links, uses, defs


def find_markdown(paths: list[Path], excludes: list[str]) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        if p.is_file():
            files.append(p)
            continue
        for dirpath, dirnames, filenames in os.walk(p):
            dirnames[:] = sorted(
                d for d in dirnames if d not in SKIP_DIRS and not any(fnmatch.fnmatch(d, e) for e in excludes)
            )
            for fn in sorted(filenames):
                fp = Path(dirpath) / fn
                if fp.suffix.lower() in MD_SUFFIXES and not any(fnmatch.fnmatch(str(fp), e) for e in excludes):
                    files.append(fp)
    return files


def case_mismatch(path: Path) -> Path | None:
    """If path does not exist exactly but exists case-insensitively, return the real path."""
    parts = path.parts
    cur = Path(parts[0])
    for part in parts[1:]:
        try:
            names = os.listdir(cur)
        except OSError:
            return None
        if part in names:
            cur = cur / part
            continue
        if part in (".", ".."):
            cur = cur / part
            continue
        lower = [n for n in names if n.lower() == part.lower()]
        if not lower:
            return None
        cur = cur / lower[0]
    return cur


def _exact_names(path: Path) -> bool:
    cur = Path(path.parts[0])
    for part in path.parts[1:]:
        try:
            if part not in os.listdir(cur):
                return False
        except OSError:
            return False
        cur = cur / part
    return True


class Checker:
    def __init__(self, root: Path, ignore: list[str]):
        self.root = root.resolve()
        self.ignore = [re.compile(p) for p in ignore]
        self._anchor_cache: dict[Path, set[str]] = {}
        self.external: dict[str, list[tuple[str, int, int]]] = {}

    def anchors(self, path: Path) -> set[str]:
        path = path.resolve()
        if path not in self._anchor_cache:
            try:
                self._anchor_cache[path] = anchors_of(path.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                self._anchor_cache[path] = set()
        return self._anchor_cache[path]

    def check_file(self, md: Path) -> list[dict]:
        text = md.read_text(encoding="utf-8", errors="replace")
        links, uses, defs = extract(text)
        findings: list[dict] = []
        shown = str(md)

        def add(kind: str, line: int, col: int, link: str, message: str) -> None:
            if any(p.search(link) for p in self.ignore):
                return
            findings.append(
                {
                    "file": shown,
                    "line": line,
                    "column": col,
                    "link": link,
                    "kind": kind,
                    "severity": SEVERITY.get(kind, "error"),
                    "message": message,
                }
            )

        used_refs = set()
        for line, col, ref, explicit in uses:
            if ref in defs:
                used_refs.add(ref)
                d_line, dest = defs[ref]
                links.append((line, col, dest, False))
            elif explicit:
                add("undefined-reference", line, col, f"[{ref}]", f"reference '[{ref}]' is not defined")
        for ref, (line, dest) in sorted(defs.items(), key=lambda kv: kv[1][0]):
            if ref not in used_refs:
                add("unused-reference", line, 1, dest, f"reference '[{ref}]' is defined but never used")

        for line, col, dest, _is_image in links:
            self._check_dest(md, text, line, col, dest, add)
        return findings

    def _check_dest(self, md: Path, text: str, line: int, col: int, dest: str, add) -> None:
        if any(p.search(dest) for p in self.ignore):
            return
        if not dest.strip():
            add("empty-link", line, col, dest, "link has no destination")
            return
        if dest.startswith("//") or SCHEME_RE.match(dest):
            scheme = dest.split(":", 1)[0].lower() if not dest.startswith("//") else "https"
            if scheme in ("http", "https"):
                url = "https:" + dest if dest.startswith("//") else dest
                self.external.setdefault(url, []).append((str(md), line, col))
            return
        path_part, _, fragment = dest.partition("#")
        path_part = urllib.parse.unquote(path_part.split("?", 1)[0])
        fragment = urllib.parse.unquote(fragment)
        if not path_part:
            target = md
        elif path_part.startswith("/"):
            target = self.root / path_part.lstrip("/")
        else:
            target = md.parent / path_part
        if path_part:
            if not target.exists():
                real = case_mismatch(target.resolve()) if target.parent.exists() else None
                if real is not None:
                    add("case-mismatch", line, col, dest, f"file exists as '{real.name}' (case differs)")
                else:
                    add("missing-file", line, col, dest, f"file not found: {path_part}")
                return
            if not _exact_names(target.resolve()):
                real = case_mismatch(target.resolve())
                name = real.name if real else "?"
                add("case-mismatch", line, col, dest, f"file exists as '{name}' (case differs)")
                return
        if fragment:
            if target.is_dir() or target.suffix.lower() not in MD_SUFFIXES:
                return  # e.g. source file line anchors (#L10) are not checkable offline
            if re.fullmatch(r"L\d+(-L\d+)?", fragment):
                return
            anchors = anchors_of(text) if target == md else self.anchors(target)
            if fragment not in anchors and fragment.lower() not in anchors:
                close = difflib.get_close_matches(fragment.lower(), sorted(anchors), n=1, cutoff=0.7)
                hint = f" (did you mean #{close[0]}?)" if close else ""
                add("missing-anchor", line, col, dest, f"anchor '#{fragment}' not found{hint}")

    def check_external(self, timeout: float, workers: int) -> list[dict]:
        findings: list[dict] = []

        def probe(url: str) -> tuple[str, int | None, str]:
            headers = {"User-Agent": "docs-link-checker/0.1 (+offline-first link checker)"}
            for method in ("HEAD", "GET"):
                req = urllib.request.Request(url, method=method, headers=headers)
                try:
                    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
                        return url, resp.status, ""
                except urllib.error.HTTPError as exc:
                    if method == "HEAD" and exc.code in (403, 405, 429, 501):
                        continue
                    return url, exc.code, exc.reason if isinstance(exc.reason, str) else ""
                except (urllib.error.URLError, OSError, ValueError) as exc:
                    reason = getattr(exc, "reason", exc)
                    return url, None, str(reason)
            return url, None, "no response"

        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            results = list(pool.map(probe, sorted(self.external)))
        for url, status, err in results:
            if status is not None and status < 400:
                continue
            kind = "external-broken" if status is not None else "external-error"
            msg = f"HTTP {status} {err}".strip() if status is not None else f"request failed: {err}"
            for file, line, col in self.external[url]:
                findings.append(
                    {
                        "file": file,
                        "line": line,
                        "column": col,
                        "link": url,
                        "kind": kind,
                        "severity": "error",
                        "message": msg,
                    }
                )
        return findings


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Check relative links, anchors and references in Markdown (offline).")
    p.add_argument("paths", nargs="*", default=["."], help="Markdown files or folders (default: .)")
    p.add_argument("--root", type=Path, default=None, help="folder that '/path' links resolve against (default: cwd)")
    p.add_argument("--external", action="store_true", help="also request http(s) links (network, opt-in)")
    p.add_argument("--timeout", type=float, default=10.0, help="seconds per external request (default 10)")
    p.add_argument("--workers", type=int, default=8, help="parallel external requests (default 8)")
    p.add_argument("--ignore", action="append", default=[], metavar="REGEX", help="skip links matching REGEX")
    p.add_argument("--exclude", action="append", default=[], metavar="GLOB", help="skip files/folders matching GLOB")
    p.add_argument("--strict", action="store_true", help="warnings (unused references) also fail")
    p.add_argument("--json", action="store_true", help="print JSON")
    args = p.parse_args(argv)

    paths = [Path(x) for x in args.paths]
    for path in paths:
        if not path.exists():
            print(f"error: {path} does not exist", file=sys.stderr)
            return 2
    checker = Checker(args.root or Path.cwd(), args.ignore)
    files = find_markdown(paths, args.exclude)
    findings: list[dict] = []
    for f in files:
        findings += checker.check_file(f)
    external_count = len(checker.external)
    if args.external:
        findings += checker.check_external(args.timeout, args.workers)
    findings.sort(key=lambda f: (f["file"], f["line"], f["column"]))
    errors = [f for f in findings if f["severity"] == "error"]
    failing = findings if args.strict else errors

    if args.json:
        print(
            json.dumps(
                {
                    "files": len(files),
                    "external_links": external_count,
                    "external_checked": args.external,
                    "errors": len(errors),
                    "warnings": len(findings) - len(errors),
                    "findings": findings,
                },
                indent=2,
            )
        )
    else:
        for f in findings:
            tag = "ERROR" if f["severity"] == "error" else "WARN "
            print(f"{f['file']}:{f['line']}:{f['column']}: {tag} {f['kind']}: {f['message']}  [{f['link']}]")
        ext = (
            f"{external_count} external checked"
            if args.external
            else f"{external_count} external skipped (use --external)"
        )
        print(f"\n{len(files)} file(s), {len(errors)} error(s), {len(findings) - len(errors)} warning(s), {ext}")
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
