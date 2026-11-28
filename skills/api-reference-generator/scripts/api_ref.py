#!/usr/bin/env python3
"""Generate Markdown API reference from Python docstrings or an OpenAPI 3 document,
and report what is undocumented.

  api_ref.py python src/mypkg [--out docs/reference/api.md] [--private] [--check]
  api_ref.py openapi openapi.json [--out docs/reference/http-api.md] [--check]

Python sources are parsed with `ast`; nothing is imported or executed. `__all__` is
respected when present. Google-style (Args:/Returns:/Raises:) and NumPy-style
(Parameters / Returns with dashes) docstring sections are rendered as lists.
OpenAPI must be JSON, or YAML when PyYAML happens to be installed. Local `$ref`s
(#/components/...) are resolved.

--check prints coverage and missing documentation; exit 1 when coverage is below
--min-coverage (default 100) or, for OpenAPI, when any operation lacks a summary.

Exit codes: 0 = ok, 1 = check failed, 2 = error.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

HTTP_METHODS = ["get", "put", "post", "delete", "options", "head", "patch", "trace"]
GOOGLE_SECTIONS = {
    "args": "Parameters",
    "arguments": "Parameters",
    "parameters": "Parameters",
    "params": "Parameters",
    "keyword args": "Keyword arguments",
    "returns": "Returns",
    "return": "Returns",
    "yields": "Yields",
    "raises": "Raises",
    "examples": "Examples",
    "example": "Examples",
    "note": "Note",
    "notes": "Note",
    "attributes": "Attributes",
}


# ---------------------------------------------------------------- Python


def seg(src: str, node) -> str:
    return ast.get_source_segment(src, node) or "..."


def signature(src: str, fn) -> str:
    a = fn.args
    parts: list[str] = []
    posonly = getattr(a, "posonlyargs", [])
    positional = posonly + a.args
    defaults = [None] * (len(positional) - len(a.defaults)) + list(a.defaults)
    for i, (arg, default) in enumerate(zip(positional, defaults)):
        s = arg.arg
        if arg.annotation is not None:
            s += f": {seg(src, arg.annotation)}"
        if default is not None:
            s += f" = {seg(src, default)}" if arg.annotation is not None else f"={seg(src, default)}"
        parts.append(s)
        if posonly and i == len(posonly) - 1:
            parts.append("/")
    if a.vararg:
        parts.append("*" + a.vararg.arg + (f": {seg(src, a.vararg.annotation)}" if a.vararg.annotation else ""))
    elif a.kwonlyargs:
        parts.append("*")
    for arg, default in zip(a.kwonlyargs, a.kw_defaults):
        s = arg.arg
        if arg.annotation is not None:
            s += f": {seg(src, arg.annotation)}"
        if default is not None:
            s += f" = {seg(src, default)}" if arg.annotation is not None else f"={seg(src, default)}"
        parts.append(s)
    if a.kwarg:
        parts.append("**" + a.kwarg.arg + (f": {seg(src, a.kwarg.annotation)}" if a.kwarg.annotation else ""))
    ret = f" -> {seg(src, fn.returns)}" if fn.returns is not None else ""
    prefix = "async def " if isinstance(fn, ast.AsyncFunctionDef) else "def "
    return f"{prefix}{fn.name}({', '.join(parts)}){ret}"


def _is_numpy_header(lines: list[str], i: int) -> bool:
    return i + 1 < len(lines) and bool(lines[i].strip()) and re.match(r"^\s*-{3,}\s*$", lines[i + 1]) is not None


def render_docstring(doc: str) -> str:
    """Turn Google/NumPy docstring sections into Markdown lists."""
    lines = doc.strip("\n").splitlines()
    out: list[str] = []
    i = 0
    in_code = False
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code = not in_code
            out.append(line)
            i += 1
            continue
        if in_code:
            out.append(line)
            i += 1
            continue
        google = re.match(r"^([A-Za-z ]+):\s*$", line)
        numpy = _is_numpy_header(lines, i) and not line.startswith(" ")
        key = (google.group(1) if google else stripped).lower()
        if not ((google or numpy) and key in GOOGLE_SECTIONS):
            out.append(line)
            i += 1
            continue
        title = GOOGLE_SECTIONS[key]
        i += 2 if numpy else 1
        items: list[list] = []  # [head, [description lines]]
        while i < len(lines):
            ln = lines[i]
            if numpy and _is_numpy_header(lines, i):
                break
            if not ln.strip():
                nxt = lines[i + 1] if i + 1 < len(lines) else ""
                if numpy or nxt.startswith((" ", "\t")):
                    i += 1
                    continue
                break
            indented = ln.startswith((" ", "\t"))
            if not numpy and not indented:
                break
            depth = len(ln) - len(ln.lstrip())
            is_head = (not indented) if numpy else (not items or depth <= items[0][2])
            if is_head:
                items.append([ln.strip(), [], depth])
            elif items:
                items[-1][1].append(ln.strip())
            i += 1
        out += ["", f"**{title}**", ""]
        if title == "Examples":
            body = [it[0] for it in items] if not numpy else [x for it in items for x in [it[0], *it[1]]]
            lang = "pycon" if any(ln.startswith(">>>") for ln in body) else "python"
            out += [f"```{lang}", *body, "```", ""]
            continue
        for head, desc, _ in items:
            text = " ".join(desc)
            if numpy:
                m = re.match(r"^([\w*]+)\s*:\s*(.+)$", head)
                if m and title != "Returns":
                    out.append(f"- `{m.group(1)}` ({m.group(2).strip()}): {text}".rstrip(": "))
                else:
                    out.append(f"- {head}: {text}".rstrip(": "))
                continue
            full = (head + " " + text).strip()
            m = re.match(r"^([\w*]+)\s*(?:\(([^)]*)\))?\s*:\s*(.*)$", full)
            if m and title in ("Parameters", "Keyword arguments", "Attributes", "Raises"):
                typ = f" ({m.group(2)})" if m.group(2) else ""
                out.append(f"- `{m.group(1)}`{typ}: {m.group(3)}")
            else:
                out.append(f"- {full}")
        out.append("")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip() + "\n"


def is_public(name: str, private: bool) -> bool:
    if private:
        return not (name.startswith("__") and not name.endswith("__"))
    return not name.startswith("_")


def module_name(path: Path, base: Path) -> str:
    rel = path.relative_to(base) if base.is_dir() else Path(path.name)
    parts = list(rel.with_suffix("").parts)
    if base.is_dir():
        parts.insert(0, base.name)
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts) or path.stem


def analyse_module(path: Path, base: Path, private: bool) -> dict:
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(path))
    exported = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets):
            try:
                exported = set(ast.literal_eval(node.value))
            except ValueError:
                exported = None
    items = []

    def wanted(name: str) -> bool:
        if exported is not None:
            return name in exported
        return is_public(name, private)

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and wanted(node.name):
            items.append(
                {
                    "kind": "function",
                    "name": node.name,
                    "signature": signature(src, node),
                    "doc": ast.get_docstring(node),
                    "line": node.lineno,
                }
            )
        elif isinstance(node, ast.ClassDef) and wanted(node.name):
            bases = ", ".join(seg(src, b) for b in node.bases)
            members = []
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if sub.name == "__init__" or is_public(sub.name, private) and not sub.name.startswith("__"):
                        deco = [seg(src, d) for d in sub.decorator_list]
                        members.append(
                            {
                                "kind": "property" if "property" in deco else "method",
                                "name": sub.name,
                                "signature": signature(src, sub),
                                "doc": ast.get_docstring(sub),
                                "line": sub.lineno,
                            }
                        )
            items.append(
                {
                    "kind": "class",
                    "name": node.name,
                    "signature": f"class {node.name}({bases})" if bases else f"class {node.name}",
                    "doc": ast.get_docstring(node),
                    "line": node.lineno,
                    "members": members,
                }
            )
    return {
        "module": module_name(path, base),
        "file": str(path),
        "doc": ast.get_docstring(tree),
        "items": items,
    }


def python_files(target: Path) -> list[Path]:
    if target.is_file():
        return [target]
    return sorted(
        p
        for p in target.rglob("*.py")
        if not any(
            part.startswith((".", "__pycache__")) or part in ("tests", "test") for part in p.relative_to(target).parts
        )
        and not p.name.startswith("test_")
    )


def python_markdown(mods: list[dict], title: str) -> str:
    out = [f"# {title}", ""]
    for m in mods:
        if not m["items"] and not m["doc"]:
            continue
        out += [f"## `{m['module']}`", ""]
        if m["doc"]:
            out += [render_docstring(m["doc"]), ""]
        for it in m["items"]:
            out += [f"### `{m['module']}.{it['name']}`", "", "```python", it["signature"], "```", ""]
            out += [render_docstring(it["doc"]) if it["doc"] else "*No docstring.*", ""]
            for mem in it.get("members", []):
                if mem["name"] == "__init__" and not mem["doc"]:
                    continue  # the constructor signature is shown on its own only when documented
                label = "property" if mem["kind"] == "property" else "method"
                sig = mem["signature"]
                if label == "property":
                    ret = sig.split(" -> ", 1)[1] if " -> " in sig else ""
                    sig = f"{mem['name']}: {ret}" if ret else mem["name"]
                out += [f"#### `{it['name']}.{mem['name']}` ({label})", "", "```python", sig, "```", ""]
                out += [render_docstring(mem["doc"]) if mem["doc"] else "*No docstring.*", ""]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).rstrip() + "\n"


def python_coverage(mods: list[dict]) -> tuple[int, int, list[str]]:
    total, documented, missing = 0, 0, []
    for m in mods:
        total += 1
        if m["doc"]:
            documented += 1
        else:
            missing.append(f"{m['file']}:1 module {m['module']}")
        for it in m["items"]:
            entries = [(it, f"{m['module']}.{it['name']}")]
            entries += [(mem, f"{m['module']}.{it['name']}.{mem['name']}") for mem in it.get("members", [])]
            for obj, qual in entries:
                if obj["name"] == "__init__" and not obj["doc"]:
                    continue  # documenting the class is enough
                total += 1
                if obj["doc"]:
                    documented += 1
                else:
                    missing.append(f"{m['file']}:{obj['line']} {obj['kind']} {qual}")
    return documented, total, missing


# ---------------------------------------------------------------- OpenAPI


def load_spec(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() in (".yaml", ".yml"):
        try:
            import yaml  # optional
        except ImportError as exc:
            raise ValueError(
                "YAML needs PyYAML; or convert first: "
                "python3 -c 'import sys,json,yaml;json.dump(yaml.safe_load(sys.stdin),sys.stdout)' "
                "< api.yaml > api.json"
            ) from exc
        return yaml.safe_load(text)
    return json.loads(text)


def resolve(spec: dict, obj, depth: int = 0):
    if isinstance(obj, dict) and "$ref" in obj and depth < 20:
        ref = obj["$ref"]
        if not ref.startswith("#/"):
            return obj
        cur = spec
        for part in ref[2:].split("/"):
            part = part.replace("~1", "/").replace("~0", "~")
            if not isinstance(cur, dict) or part not in cur:
                return obj
            cur = cur[part]
        return resolve(spec, cur, depth + 1)
    return obj


def schema_label(spec: dict, schema) -> str:
    if not isinstance(schema, dict):
        return ""
    if "$ref" in schema:
        return f"`{schema['$ref'].rsplit('/', 1)[-1]}`"
    s = schema
    t = s.get("type", "")
    if isinstance(t, list):
        t = " | ".join(t)
    if t == "array":
        return f"array of {schema_label(spec, s.get('items', {})) or 'any'}"
    for comb in ("oneOf", "anyOf", "allOf"):
        if comb in s:
            joiner = " & " if comb == "allOf" else " | "
            return joiner.join(schema_label(spec, x) for x in s[comb])
    extra = f" ({s['format']})" if s.get("format") else ""
    enum = f", one of {', '.join(f'`{e}`' for e in s['enum'])}" if s.get("enum") else ""
    return f"{t or 'object'}{extra}{enum}"


def schema_rows(spec: dict, schema, prefix: str = "", depth: int = 0) -> list[str]:
    schema = resolve(spec, schema)
    rows: list[str] = []
    if not isinstance(schema, dict) or depth > 3:
        return rows
    if schema.get("type") == "array":
        return schema_rows(spec, schema.get("items", {}), prefix + "[]", depth + 1)
    for sub in schema.get("allOf", []):
        rows += schema_rows(spec, sub, prefix, depth + 1)
    required = set(schema.get("required", []))
    for name, prop in (schema.get("properties") or {}).items():
        raw = prop
        prop = resolve(spec, prop)
        desc = (prop.get("description") or "").replace("\n", " ").replace("|", "\\|")
        rows.append(
            f"| `{prefix}{name}` | {schema_label(spec, raw)} | {'yes' if name in required else 'no'} | {desc} |"
        )
        if isinstance(prop, dict) and (prop.get("properties") or prop.get("type") == "array") and depth < 2:
            rows += schema_rows(spec, prop, f"{prefix}{name}.", depth + 1)
    return rows


def operations(spec: dict):
    for path, item in (spec.get("paths") or {}).items():
        item = resolve(spec, item)
        shared = item.get("parameters", [])
        for method in HTTP_METHODS:
            if method in item:
                yield path, method, item[method], shared


def openapi_markdown(spec: dict) -> str:
    info = spec.get("info", {})
    out = [f"# {info.get('title', 'API reference')}", ""]
    if info.get("version"):
        out += [f"Version: `{info['version']}`", ""]
    if info.get("description"):
        out += [info["description"].strip(), ""]
    servers = spec.get("servers") or []
    if servers:
        out += ["## Servers", ""] + [f"- `{s.get('url')}` {s.get('description', '')}".rstrip() for s in servers] + [""]
    schemes = (spec.get("components") or {}).get("securitySchemes") or {}
    if schemes:
        out += ["## Authentication", ""]
        for name, sch in schemes.items():
            sch = resolve(spec, sch)
            kind = sch.get("type", "")
            detail = sch.get("scheme") or sch.get("in", "")
            label = f"{kind} {detail}".strip()
            out.append(f"- `{name}`: {label}. {sch.get('description', '')}".rstrip())
        out.append("")
    groups: dict[str, list] = {}
    for path, method, op, shared in operations(spec):
        tag = (op.get("tags") or ["Endpoints"])[0]
        groups.setdefault(tag, []).append((path, method, op, shared))
    tag_desc = {t.get("name"): t.get("description", "") for t in spec.get("tags", []) if isinstance(t, dict)}
    for tag, ops in groups.items():
        out += [f"## {tag}", ""]
        if tag_desc.get(tag):
            out += [tag_desc[tag], ""]
        for path, method, op, shared in ops:
            heading = f"### `{method.upper()} {path}`"
            out += [heading, ""]
            if op.get("deprecated"):
                out += ["> **Deprecated.**", ""]
            if op.get("summary"):
                out += [f"**{op['summary'].strip()}**", ""]
            if op.get("description"):
                out += [op["description"].strip(), ""]
            if op.get("operationId"):
                out += [f"Operation ID: `{op['operationId']}`", ""]
            params = [resolve(spec, p) for p in shared + op.get("parameters", [])]
            if params:
                out += ["| Parameter | In | Type | Required | Description |", "| --- | --- | --- | --- | --- |"]
                for prm in params:
                    desc = (prm.get("description") or "").replace("\n", " ").replace("|", "\\|")
                    out.append(
                        f"| `{prm.get('name')}` | {prm.get('in')} | {schema_label(spec, prm.get('schema', {}))} | "
                        f"{'yes' if prm.get('required') else 'no'} | {desc} |"
                    )
                out.append("")
            body = resolve(spec, op.get("requestBody"))
            if isinstance(body, dict) and body.get("content"):
                ctype, media = next(iter(body["content"].items()))
                out += [f"**Request body** (`{ctype}`{', required' if body.get('required') else ''})", ""]
                if body.get("description"):
                    out += [body["description"].strip(), ""]
                rows = schema_rows(spec, media.get("schema", {}))
                if rows:
                    out += ["| Field | Type | Required | Description |", "| --- | --- | --- | --- |"] + rows + [""]
                example = media.get("example")
                if example is None and media.get("examples"):
                    first = next(iter(media["examples"].values()))
                    example = resolve(spec, first).get("value")
                if example is not None:
                    out += ["```json", json.dumps(example, indent=2), "```", ""]
            responses = op.get("responses") or {}
            if responses:
                out += ["| Status | Description | Body |", "| --- | --- | --- |"]
                for code, resp in responses.items():
                    resp = resolve(spec, resp)
                    content = resp.get("content") or {}
                    label = ""
                    if content:
                        ctype, media = next(iter(content.items()))
                        label = f"{schema_label(spec, media.get('schema', {}))} (`{ctype}`)"
                    desc = (resp.get("description") or "").replace("\n", " ").replace("|", "\\|")
                    out.append(f"| {code} | {desc} | {label} |")
                out.append("")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).rstrip() + "\n"


def openapi_problems(spec: dict) -> tuple[int, int, list[str]]:
    problems: list[str] = []
    total = documented = 0
    if not str(spec.get("openapi", "")).startswith("3"):
        problems.append(f"document is not OpenAPI 3.x (openapi: {spec.get('openapi') or spec.get('swagger')})")
    if not (spec.get("info") or {}).get("description"):
        problems.append("info.description is empty")
    for path, method, op, shared in operations(spec):
        where = f"{method.upper()} {path}"
        total += 1
        ok = True
        if not op.get("summary"):
            problems.append(f"{where}: no summary")
            ok = False
        if not op.get("operationId"):
            problems.append(f"{where}: no operationId")
        for prm in shared + op.get("parameters", []):
            prm = resolve(spec, prm)
            if not prm.get("description"):
                problems.append(f"{where}: parameter '{prm.get('name')}' has no description")
                ok = False
        responses = op.get("responses") or {}
        if not responses:
            problems.append(f"{where}: no responses")
            ok = False
        for code, resp in responses.items():
            if not resolve(spec, resp).get("description"):
                problems.append(f"{where}: response {code} has no description")
                ok = False
        if not any(str(c).startswith(("4", "5")) or c == "default" for c in responses):
            problems.append(f"{where}: no error response documented")
        documented += 1 if ok else 0
    return documented, total, problems


# ---------------------------------------------------------------- CLI


def write_or_print(text: str, out: Path | None) -> None:
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out}", file=sys.stderr)
    else:
        sys.stdout.write(text)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Generate Markdown API reference from Python docstrings or OpenAPI.")
    sub = p.add_subparsers(dest="cmd", required=True)
    pp = sub.add_parser("python", help="document a Python file or package (parsed, never imported)")
    pp.add_argument("target", type=Path)
    pp.add_argument("--title", default=None, help="page title (default: '<package> API reference')")
    pp.add_argument("--private", action="store_true", help="include _private names")
    po = sub.add_parser("openapi", help="document an OpenAPI 3 JSON (or YAML with PyYAML) file")
    po.add_argument("target", type=Path)
    for sp in (pp, po):
        sp.add_argument("--out", type=Path, help="write Markdown here instead of stdout")
        sp.add_argument("--check", action="store_true", help="report undocumented items instead of generating")
        sp.add_argument("--min-coverage", type=float, default=100.0, help="with --check: percent required")
        sp.add_argument("--json", action="store_true", help="with --check: print JSON")
    args = p.parse_args(argv)
    if not args.target.exists():
        print(f"error: {args.target} not found", file=sys.stderr)
        return 2
    try:
        if args.cmd == "python":
            files = python_files(args.target)
            if not files:
                print(f"error: no .py files in {args.target}", file=sys.stderr)
                return 2
            mods = [analyse_module(f, args.target, args.private) for f in files]
            if args.check:
                documented, total, missing = python_coverage(mods)
                return report(documented, total, missing, args)
            title = args.title or f"{args.target.stem if args.target.is_file() else args.target.name} API reference"
            write_or_print(python_markdown(mods, title), args.out)
            return 0
        spec = load_spec(args.target)
        if not isinstance(spec, dict) or "paths" not in spec:
            print("error: not an OpenAPI document (no 'paths')", file=sys.stderr)
            return 2
        if args.check:
            documented, total, problems = openapi_problems(spec)
            return report(documented, total, problems, args)
        write_or_print(openapi_markdown(spec), args.out)
        return 0
    except (SyntaxError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


def report(documented: int, total: int, missing: list[str], args) -> int:
    pct = 100.0 * documented / total if total else 100.0
    failed = pct < args.min_coverage
    if args.json:
        print(json.dumps({"documented": documented, "total": total, "coverage": round(pct, 1), "missing": missing}))
    else:
        for m in missing:
            print(f"MISSING {m}")
        print(f"\ncoverage: {documented}/{total} ({pct:.1f}%), required {args.min_coverage:g}%")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
