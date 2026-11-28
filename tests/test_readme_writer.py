import json

from conftest import FIXTURES, load_script, run_script

SKILL, SCRIPT = "readme-writer", "readme_score.py"
m = load_script(SKILL, SCRIPT)
README = FIXTURES / "readme"


def by_id(result):
    return {c["id"]: c for c in result["checks"]}


def test_weights_sum_to_100():
    assert sum(c["weight"] for c in m.score("# x\n")["checks"]) == 100


def test_good_readme_scores_full():
    result = m.score((README / "good.md").read_text())
    assert result["score"] == 100 and result["grade"] == "A"


def test_bad_readme_findings():
    result = m.score((README / "bad.md").read_text())
    checks = by_id(result)
    assert not checks["title"]["passed"]
    assert not checks["usage"]["passed"]
    assert not checks["license"]["passed"]
    assert not checks["code-language"]["passed"]
    assert not checks["no-placeholders"]["passed"] and "TODO" in checks["no-placeholders"]["fix"]
    assert checks["install"]["passed"]
    assert result["score"] < 50 and result["grade"] in ("D", "F")


def test_heading_skips_and_multiple_h1():
    checks = by_id(m.score("# A\n\n#### Deep\n\n# B\n"))
    assert not checks["heading-structure"]["passed"]
    assert "H1 -> H4" in checks["heading-structure"]["fix"]


def test_setext_title_and_description():
    text = "My Tool\n=======\n\nMy Tool converts Markdown tables into CSV files for spreadsheets.\n\n## Usage\n"
    checks = by_id(m.score(text))
    assert checks["title"]["passed"] and checks["description"]["passed"] and checks["usage"]["passed"]


def test_long_readme_needs_toc():
    body = "# T\n\nA description that is long enough to count as a real paragraph.\n\n"
    body += "".join(f"## Section {i}\n\ntext\n\n" for i in range(60))
    assert not by_id(m.score(body))["toc"]["passed"]
    toc = "- [Section 1](#section-1)\n- [Section 2](#section-2)\n- [Section 3](#section-3)\n- [Section 4](#section-4)\n"
    assert by_id(m.score(body.replace("## Section 0", toc + "\n## Section 0")))["toc"]["passed"]


def test_placeholders_in_code_are_ignored():
    text = "# T\n\n```bash\n# TODO later\n```\n"
    assert by_id(m.score(text))["no-placeholders"]["passed"]


def test_cli(tmp_path):
    good = run_script(SKILL, SCRIPT, str(README / "good.md"))
    assert good.returncode == 0 and "100/100" in good.stdout
    bad = run_script(SKILL, SCRIPT, str(README / "bad.md"), "--json")
    assert bad.returncode == 1 and json.loads(bad.stdout)["score"] < 70
    low_bar = run_script(SKILL, SCRIPT, str(README / "bad.md"), "--min-score", "10")
    assert low_bar.returncode == 0
    stdin = run_script(SKILL, SCRIPT, "-", "--json", stdin="# X\n")
    assert json.loads(stdin.stdout)["file"] == "-"
    assert run_script(SKILL, SCRIPT, str(tmp_path / "nope.md")).returncode == 2
