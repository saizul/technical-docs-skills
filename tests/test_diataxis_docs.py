import json

import pytest

from conftest import FIXTURES, load_script, run_script

SKILL, SCRIPT = "diataxis-docs", "diataxis_check.py"
m = load_script(SKILL, SCRIPT)
D = FIXTURES / "diataxis"


@pytest.mark.parametrize(
    "name,expected",
    [("tutorial.md", "tutorial"), ("reference.md", "reference"), ("explanation.md", "explanation")],
)
def test_inference(name, expected):
    assert m.analyse((D / name).read_text())["inferred"] == expected


def test_front_matter_wins():
    a = m.analyse((D / "howto.md").read_text())
    assert a["declared"] == "how-to" and a["inferred"] == "how-to"


@pytest.mark.parametrize("name", ["tutorial.md", "howto.md", "reference.md", "explanation.md"])
def test_good_pages_have_no_errors_or_warnings(name):
    a = m.analyse((D / name).read_text())
    doc_type = a["declared"] or a["inferred"]
    assert [f for f in m.check(a, doc_type) if f["severity"] != "info"] == []


def test_mixed_howto():
    a = m.analyse((D / "mixed-howto.md").read_text())
    found = {f["check"]: f["severity"] for f in m.check(a, "how-to")}
    assert found["steps"] == "error"
    assert {"prerequisites", "verify", "mixed-explanation", "type-mismatch"} <= set(found)


def test_wrong_type_checks():
    a = m.analyse((D / "howto.md").read_text())
    ref = {f["check"] for f in m.check(a, "reference")}
    assert "mixed-how-to" in ref
    expl = {f["check"] for f in m.check(a, "explanation")}
    assert "mixed-how-to" in expl
    tut = {f["check"] for f in m.check(m.analyse((D / "reference.md").read_text()), "tutorial")}
    assert {"steps", "outcome"} <= tut


def test_alias_and_unclassified(tmp_path):
    (tmp_path / "concept.md").write_text("---\ntype: concept\n---\n# Thing\n\nText.\n")
    assert m.analyse((tmp_path / "concept.md").read_text())["declared"] == "explanation"
    (tmp_path / "blank.md").write_text("# Notes\n\nhello\n")
    r = run_script(SKILL, SCRIPT, str(tmp_path / "blank.md"), "--json")
    data = json.loads(r.stdout)
    assert data["files"][0]["type"] is None and data["files"][0]["findings"][0]["check"] == "unclassified"


@pytest.mark.parametrize("doc_type", m.TYPES)
def test_scaffolds_pass_their_own_checks(tmp_path, doc_type):
    r = run_script(SKILL, SCRIPT, "--scaffold", doc_type, "--title", "How to Rotate keys")
    assert r.returncode == 0 and f"diataxis: {doc_type}" in r.stdout
    page = tmp_path / "page.md"
    page.write_text(r.stdout)
    a = m.analyse(page.read_text())
    assert [f for f in m.check(a, doc_type) if f["severity"] == "error"] == []
    if doc_type == "how-to":
        assert "# How to rotate keys" in r.stdout


def test_cli():
    folder = run_script(SKILL, SCRIPT, str(D), "--json")
    data = json.loads(folder.stdout)
    assert folder.returncode == 1  # mixed-howto has an error
    assert data["coverage"] == {"tutorial": 1, "how-to": 2, "reference": 1, "explanation": 1}
    one = run_script(SKILL, SCRIPT, str(D / "howto.md"), "--fail-on", "warning")
    assert one.returncode == 0
    forced = run_script(SKILL, SCRIPT, str(D / "explanation.md"), "--type", "tutorial")
    assert forced.returncode == 1 and "tutorial (option)" in forced.stdout
    assert run_script(SKILL, SCRIPT, "missing.md").returncode == 2
    assert run_script(SKILL, SCRIPT).returncode == 2
