import json
import shutil

import pytest

from conftest import FIXTURES, load_script, run_script

SKILL, SCRIPT = "code-sample-tester", "check_code_blocks.py"
m = load_script(SKILL, SCRIPT)
CODE = FIXTURES / "code"
HAS_BASH = shutil.which("bash") or shutil.which("sh")


def results(name, run=False):
    out, prev = [], None
    for block in m.extract_blocks((CODE / name).read_text()):
        r = m.check_block(block, prev, run, 5)
        if block.get("_source") and r["status"] == "ok":
            prev = block["_source"]
        out.append(r)
    return out


def test_extract_blocks_and_markers():
    blocks = m.extract_blocks((CODE / "samples.md").read_text())
    langs = [b["lang"] for b in blocks]
    assert langs[:3] == ["python", "python", "python"] and "" in langs
    assert blocks[2]["markers"] == ["expect-error"]
    skipped = [b for b in blocks if "skip" in b["markers"]]
    assert len(skipped) == 2


def test_indented_fence_and_tilde():
    text = "1. Step\n\n   ```python\n   x = 1\n   ```\n\n~~~json\n{}\n~~~\n"
    blocks = m.extract_blocks(text)
    assert [(b["lang"], b["code"]) for b in blocks] == [("python", "x = 1\n"), ("json", "{}\n")]


def test_pycon_and_console_sources():
    assert m.pycon_source(">>> x = 1\n>>> if x:\n...     print(x)\n1\n") == "x = 1\nif x:\n    print(x)\n"
    assert m.console_source("$ echo a \\\n  b\nout\n$ ls\n") == "echo a \\\n  b\nls\n"


@pytest.mark.skipif(not HAS_BASH, reason="needs bash or sh")
def test_samples_syntax_mode():
    res = results("samples.md")
    by_line = {r["line"]: r for r in res}
    statuses = [r["status"] for r in res]
    assert statuses.count("fail") == 4
    fails = {r["lang"] for r in res if r["status"] == "fail"}
    assert fails == {"python", "bash", "console", "json"}
    console = next(r for r in res if r["lang"] == "console")
    assert "placeholder" in console["message"]
    sh = next(r for r in res if r["lang"] == "sh")
    assert sh["status"] == "ok" and "pipes a download into a shell" in sh["hints"]
    expect = [r for r in res if r["message"].startswith("failed as expected")]
    assert len(expect) == 1
    assert any(r["lang"] == "javascript" and r["status"] == "skipped" for r in res)
    assert any(r["lang"] == "toml" for r in res)
    assert all(r["status"] != "fail" for line, r in by_line.items() if r["lang"] == "pycon")


def test_run_mode_and_continue():
    res = results("run.md", run=True)
    assert [r["status"] for r in res] == ["ok", "ok", "ok", "fail", "ok"]
    assert "boom" in res[3]["message"]


def test_run_is_isolated(tmp_path):
    md = tmp_path / "env.md"
    md.write_text(
        '```python\nimport os, pathlib\nassert "SECRET_TOKEN" not in os.environ\nprint(pathlib.Path.cwd())\n```\n'
    )
    r = run_script(SKILL, SCRIPT, str(md), "--run", "--json")
    assert r.returncode == 0, r.stdout


def test_expect_error_that_passes_fails():
    block = {"line": 1, "lang": "python", "kind": "python", "code": "x = 1\n", "markers": ["expect-error"]}
    assert m.check_block(block, None, False, 5)["status"] == "fail"


def test_timeout():
    r = run_script(SKILL, SCRIPT, str(CODE / "slow.md"), "--run", "--timeout", "1")
    assert r.returncode == 1 and "timed out" in r.stdout


def test_cli():
    good = run_script(SKILL, SCRIPT, str(CODE / "good.md"))
    assert good.returncode == 0 and "nothing executed" in good.stdout
    bad = run_script(SKILL, SCRIPT, str(CODE / "samples.md"), "--json")
    data = json.loads(bad.stdout)
    assert bad.returncode == 1 and data["mode"] == "syntax" and data["counts"]["fail"] >= 3
    py_only = run_script(SKILL, SCRIPT, str(CODE / "samples.md"), "--lang", "json", "--json")
    assert {b["lang"] for b in json.loads(py_only.stdout)["blocks"]} == {"json"}
    strict = run_script(SKILL, SCRIPT, str(CODE / "samples.md"), "--lang", "", "--strict", "--json")
    assert any(b["message"].endswith("(--strict)") for b in json.loads(strict.stdout)["blocks"])
    assert run_script(SKILL, SCRIPT, "missing.md").returncode == 2
