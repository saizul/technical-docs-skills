#!/usr/bin/env python3
"""Extract fenced code blocks from Markdown and check them.

Default (safe) mode never executes anything:
  python / py / python3      compile() syntax check
  pycon                      '>>>' / '...' lines compiled as a session
  bash / sh / shell / zsh    'bash -n' (or 'sh -n') syntax check, plus risky-pattern hints
  console / shell-session    '$ ' prompt lines extracted, then syntax-checked as shell
  json                       json.loads
  toml                       tomllib (Python 3.11+)
Other languages are listed as skipped.

--run executes Python blocks (only Python, never shell) in a subprocess: isolated mode
(-I), fresh temporary working directory, minimal environment, timeout. This is NOT a
security sandbox: only use it on docs you trust, ideally in a container or CI.

Per-block markers (an HTML comment on the line before the fence):
  <!-- code-test: skip -->           do not check this block
  <!-- code-test: expect-error -->   the block is meant to fail (syntax or run)
  <!-- code-test: continue -->       prepend the previous Python block of the file (setup)
The info string also works: ```python skip

Exit codes: 0 = all checked blocks pass, 1 = failures, 2 = usage error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FENCE_RE = re.compile(r"^(\s*)(`{3,}|~{3,})\s*([^\s`{]*)?\s*(\{[^}]*\})?\s*(.*)$")
MARKER_RE = re.compile(r"<!--\s*code-test:\s*([a-z-]+)\s*-->", re.I)
LANGS = {
    "python": "python",
    "py": "python",
    "python3": "python",
    "pycon": "pycon",
    "bash": "shell",
    "sh": "shell",
    "shell": "shell",
    "zsh": "shell",
    "console": "console",
    "shell-session": "console",
    "terminal": "console",
    "json": "json",
    "toml": "toml",
}
RISKY = [
    (re.compile(r"\b(curl|wget)\b[^|\n]*\|\s*(sudo\s+)?(ba|z)?sh\b"), "pipes a download into a shell"),
    (re.compile(r"\brm\s+-[a-z]*r[a-z]*f?\s+(/|~|\$HOME)(\s|$)"), "deletes a home or root folder"),
    (re.compile(r"\bchmod\s+(-R\s+)?777\b"), "chmod 777"),
    (re.compile(r"\bsudo\b"), "uses sudo; say why it is needed"),
    (re.compile(r"--no-verify\b|--insecure\b|\s-k\s"), "disables verification"),
]
PLACEHOLDER_RE = re.compile(r"<[A-Za-z][\w-]*(?:\s[\w-]+)*>")


def extract_blocks(text: str) -> list[dict]:
    blocks: list[dict] = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        m = FENCE_RE.match(lines[i])
        if not m:
            i += 1
            continue
        indent, fence, lang, attrs, rest = m.group(1), m.group(2), (m.group(3) or ""), m.group(4) or "", m.group(5)
        if fence[0] == "`" and "`" in rest:
            i += 1
            continue
        if attrs and not lang:
            am = re.search(r"\.([\w-]+)", attrs)
            lang = am.group(1) if am else ""
        start = i + 1
        markers = set()
        j = i - 1
        while j >= 0 and (not lines[j].strip() or MARKER_RE.search(lines[j])):
            for mm in MARKER_RE.finditer(lines[j]):
                markers.add(mm.group(1).lower())
            if not lines[j].strip() and j < i - 1:
                break
            j -= 1
        words = (rest + " " + attrs).lower()
        for w in ("skip", "expect-error", "continue"):
            if re.search(rf"(?<![\w-]){w}(?![\w-])", words):
                markers.add(w)
        body: list[str] = []
        i += 1
        while i < len(lines):
            cm = re.match(r"^\s*(`{3,}|~{3,})\s*$", lines[i])
            if cm and cm.group(1)[0] == fence[0] and len(cm.group(1)) >= len(fence):
                break
            ln = lines[i]
            if indent and ln.startswith(indent):
                ln = ln[len(indent) :]
            body.append(ln)
            i += 1
        blocks.append(
            {
                "line": start,
                "lang": lang.lower(),
                "kind": LANGS.get(lang.lower()),
                "code": "\n".join(body) + "\n",
                "markers": sorted(markers),
            }
        )
        i += 1
    return blocks


def pycon_source(code: str) -> str:
    out = []
    for ln in code.splitlines():
        if ln.startswith((">>> ", "... ")) or ln in (">>>", "..."):
            out.append(ln[4:])
    return "\n".join(out) + "\n"


def console_source(code: str) -> str:
    out = []
    cont = False
    for ln in code.splitlines():
        s = ln.lstrip()
        if s.startswith("$ ") or s == "$":
            out.append(s[2:])
            cont = s.endswith("\\")
        elif cont:
            out.append(ln)
            cont = ln.endswith("\\")
    return "\n".join(out) + "\n"


def shell_check(code: str) -> tuple[str, str]:
    shell = shutil.which("bash") or shutil.which("sh")
    if not shell:
        return "skipped", "no bash/sh found"
    with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False, encoding="utf-8") as fh:
        fh.write(code)
        path = fh.name
    try:
        r = subprocess.run([shell, "-n", path], capture_output=True, text=True, timeout=20, check=False)
    finally:
        os.unlink(path)
    if r.returncode == 0:
        return "ok", ""
    msg = " | ".join(r.stderr.strip().replace(path, "<block>").splitlines())
    if PLACEHOLDER_RE.search(code):
        msg += ' (hint: <placeholder> text is parsed as redirection; use "$VAR" or quote it)'
    return "fail", msg


def run_python(code: str, timeout: float) -> tuple[str, str]:
    with tempfile.TemporaryDirectory(prefix="code-sample-") as tmp:
        script = Path(tmp) / "block.py"
        script.write_text(code, encoding="utf-8")
        env = {"PATH": os.environ.get("PATH", ""), "HOME": tmp, "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
        if os.name == "nt":
            env["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", "")
        try:
            r = subprocess.run(
                [sys.executable, "-I", str(script)],
                cwd=tmp,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
                stdin=subprocess.DEVNULL,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return "fail", f"timed out after {timeout:g}s"
    if r.returncode == 0:
        return "ok", ""
    err = r.stderr.strip().splitlines()
    return "fail", (err[-1] if err else f"exit code {r.returncode}")


def check_block(block: dict, prev_python: str | None, run: bool, timeout: float) -> dict:
    kind, code = block["kind"], block["code"]
    res = {"line": block["line"], "lang": block["lang"] or "(none)", "status": "skipped", "message": "", "hints": []}
    if "skip" in block["markers"]:
        res["message"] = "marked skip"
        return res
    if kind is None:
        res["message"] = "language not checked" if block["lang"] else "no language on the fence"
        return res
    status, msg = "ok", ""
    if kind in ("python", "pycon"):
        src = pycon_source(code) if kind == "pycon" else code
        if "continue" in block["markers"] and prev_python:
            src = prev_python + src
        try:
            compile(src, f"<block line {block['line']}>", "exec")
        except SyntaxError as exc:
            status, msg = "fail", f"SyntaxError: {exc.msg} (block line {exc.lineno})"
        if status == "ok" and run and kind == "python":
            status, msg = run_python(src, timeout)
        block["_source"] = src
    elif kind in ("shell", "console"):
        src = console_source(code) if kind == "console" else code
        if kind == "console" and not src.strip():
            res["message"] = "no '$ ' prompt lines"
            return res
        status, msg = shell_check(src)
        for rx, why in RISKY:
            if rx.search(src):
                res["hints"].append(why)
    elif kind == "json":
        try:
            json.loads(code)
        except json.JSONDecodeError as exc:
            status, msg = "fail", f"JSON: {exc.msg} at line {exc.lineno} col {exc.colno}"
    elif kind == "toml":
        try:
            import tomllib
        except ImportError:
            res["message"] = "tomllib needs Python 3.11+"
            return res
        try:
            tomllib.loads(code)
        except tomllib.TOMLDecodeError as exc:
            status, msg = "fail", f"TOML: {exc}"
    if "expect-error" in block["markers"]:
        if status == "fail":
            status, msg = "ok", f"failed as expected ({msg})"
        elif status == "ok":
            status, msg = "fail", "marked expect-error but passed"
    res["status"], res["message"] = status, msg
    return res


def find_files(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            for dirpath, dirnames, filenames in os.walk(p):
                dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d != "node_modules")
                files += [
                    Path(dirpath) / f for f in sorted(filenames) if f.lower().endswith((".md", ".markdown", ".mdx"))
                ]
    return files


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Syntax-check (or run) fenced code blocks in Markdown docs.")
    p.add_argument("paths", nargs="+", help="Markdown files or folders")
    p.add_argument("--run", action="store_true", help="execute Python blocks in a subprocess (trusted docs only)")
    p.add_argument("--timeout", type=float, default=10.0, help="seconds per executed block (default 10)")
    p.add_argument("--lang", default="", help="comma-separated languages to check (default: all supported)")
    p.add_argument("--strict", action="store_true", help="fail on code blocks without a language")
    p.add_argument("--json", action="store_true", help="print JSON")
    args = p.parse_args(argv)
    missing = [x for x in args.paths if not Path(x).exists()]
    if missing:
        print(f"error: not found: {', '.join(missing)}", file=sys.stderr)
        return 2
    only = {x.strip().lower() for x in args.lang.split(",") if x.strip()}
    results = []
    for f in find_files([Path(x) for x in args.paths]):
        prev_python = None
        for block in extract_blocks(f.read_text(encoding="utf-8", errors="replace")):
            if only and block["lang"] not in only and (block["kind"] or "") not in only:
                continue
            r = check_block(block, prev_python, args.run, args.timeout)
            if block.get("_source") and r["status"] == "ok":
                prev_python = block["_source"]
            if args.strict and not block["lang"] and "skip" not in block["markers"]:
                r["status"], r["message"] = "fail", "no language on the fence (--strict)"
            results.append({"file": str(f), **r})
    counts = {s: sum(1 for r in results if r["status"] == s) for s in ("ok", "fail", "skipped")}
    if args.json:
        print(json.dumps({"mode": "run" if args.run else "syntax", "counts": counts, "blocks": results}, indent=2))
    else:
        for r in results:
            if r["status"] == "ok" and not r["hints"]:
                continue
            tag = {"ok": "OK  ", "fail": "FAIL", "skipped": "SKIP"}[r["status"]]
            line = f"{r['file']}:{r['line']}: {tag} [{r['lang']}] {r['message']}".rstrip()
            print(line)
            for h in r["hints"]:
                print(f"    hint: {h}")
        mode = "run" if args.run else "syntax check, nothing executed"
        summary = f"{counts['ok']} ok, {counts['fail']} failed, {counts['skipped']} skipped"
        print(f"\n{len(results)} block(s): {summary} ({mode})")
    return 1 if counts["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
