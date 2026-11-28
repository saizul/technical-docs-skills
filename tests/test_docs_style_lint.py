import json

import pytest

from conftest import FIXTURES, load_script, run_script

SKILL, SCRIPT = "docs-style-lint", "style_lint.py"
m = load_script(SKILL, SCRIPT)
STYLE = FIXTURES / "style"
DEFAULT = set(m.RULES) - m.DEFAULT_OFF


def lint(text, enabled=None, max_words=30, terms=None):
    return m.lint_text(text, enabled or DEFAULT, max_words, terms)


def rules(findings):
    return [f["rule"] for f in findings]


def test_bad_fixture():
    found = lint((STYLE / "bad.md").read_text())
    counts = {r: rules(found).count(r) for r in m.RULES}
    assert counts["repeated-word"] == 1
    assert counts["long-sentence"] == 1
    assert counts["inclusive-language"] == 6  # whitelist, guys, sanity check, master, slave, blacklist (table)
    assert counts["future-tense"] == 0
    assert counts["passive-voice"] >= 3
    matches = {f["match"].lower() for f in found}
    assert {"whitelist", "guys", "sanity check", "slave", "in order to", "utilize", "simply"} <= matches


def test_skips_code_urls_and_directives():
    found = lint((STYLE / "bad.md").read_text())
    lines = {f["line"] for f in found}
    text = (STYLE / "bad.md").read_text().splitlines()
    code_lines = {i + 1 for i, ln in enumerate(text) if "echo" in ln or "code is ignored" in ln}
    assert not lines & code_lines
    inline_line = next(i + 1 for i, ln in enumerate(text) if ln.startswith("Inline `whitelist`"))
    assert not any(f["line"] == inline_line and f["rule"] == "inclusive-language" for f in found)
    next_line = next(i + 1 for i, ln in enumerate(text) if ln.startswith("This line simply"))
    assert next_line not in lines
    region = next(i + 1 for i, ln in enumerate(text) if ln.startswith("The blacklist here"))
    region_rules = {f["rule"] for f in found if f["line"] == region}
    assert "inclusive-language" not in region_rules and "filler-word" in region_rules
    assert 1 not in lines and 2 not in lines  # front matter


def test_good_fixture_clean():
    assert lint((STYLE / "good.md").read_text()) == []


@pytest.mark.parametrize(
    "text,rule,expected",
    [
        ("The file was deleted by the job.", "passive-voice", True),
        ("The job deletes the file.", "passive-voice", False),
        ("The feature is enabled.", "passive-voice", False),
        ("Results are written to disk.", "passive-voice", True),
        ("This will create a file.", "future-tense", True),
        ("Add it to the the list.", "repeated-word", True),
        ("I said that that was fine.", "repeated-word", False),
        ("Use the allowlist.", "inclusive-language", False),
        ("Use the white-list.", "inclusive-language", True),
        ("Ask him or her.", "inclusive-language", False),
        ("Ask he/she.", "inclusive-language", True),
        ("Prior to install, read e.g. the FAQ.", "wordy-phrase", True),
    ],
)
def test_rules(text, rule, expected):
    enabled = DEFAULT | {"future-tense"}
    assert (rule in rules(lint(text, enabled))) is expected


def test_long_sentence_and_abbreviations():
    long = " ".join(f"w{i}" for i in range(31)) + "."
    assert rules(lint(long)) == ["long-sentence"]
    assert lint(long, max_words=40) == []
    two = ("Short one here. " * 5).strip()
    assert lint(two) == []
    abbrev = "Use a tool, e.g. the linter. " + " ".join(f"w{i}" for i in range(10)) + "."
    assert "long-sentence" not in rules(lint(abbrev, DEFAULT - {"wordy-phrase"}))


def test_positions_and_list_items():
    text = "# Title\n\n- First item is fine.\n- Second item mentions a whitelist.\n"
    (f,) = lint(text)
    assert (f["line"], f["column"], f["match"]) == (4, 26, "whitelist")


def test_heading_only_some_rules():
    assert lint("# Simply the best whitelist\n") and rules(lint("# Simply the best\n")) == []


def test_custom_terms():
    found = lint("Click on Save.\n", terms={"click on": "click"})
    assert rules(found) == ["wordy-phrase"] and "use click" in found[0]["message"]


def test_cli(tmp_path):
    bad = run_script(SKILL, SCRIPT, str(STYLE / "bad.md"), "--json")
    data = json.loads(bad.stdout)
    assert bad.returncode == 1 and data["failing"] >= 8
    assert run_script(SKILL, SCRIPT, str(STYLE / "good.md"), "--fail-on", "suggestion").returncode == 0
    only = run_script(SKILL, SCRIPT, str(STYLE / "bad.md"), "--only", "repeated-word", "--json")
    assert {f["rule"] for f in json.loads(only.stdout)["findings"]} == {"repeated-word"}
    errors_only = run_script(SKILL, SCRIPT, str(STYLE / "bad.md"), "--disable", "repeated-word", "--fail-on", "error")
    assert errors_only.returncode == 0
    cfg = tmp_path / "cfg.json"
    cfg.write_text(json.dumps({"disable": ["inclusive-language", "long-sentence", "repeated-word"]}))
    assert run_script(SKILL, SCRIPT, str(STYLE / "bad.md"), "--config", str(cfg)).returncode == 0
    example = m.Path(m.__file__).resolve().parent.parent / "assets" / "style-lint.example.json"
    assert run_script(SKILL, SCRIPT, str(STYLE / "good.md"), "--config", str(example)).returncode == 0
    assert run_script(SKILL, SCRIPT, "-", stdin="Use the whitelist.\n").returncode == 1
    assert run_script(SKILL, SCRIPT, str(STYLE), "--only", "nope").returncode == 2
    assert run_script(SKILL, SCRIPT, str(tmp_path / "missing.md")).returncode == 2
    assert "future-tense" in run_script(SKILL, SCRIPT, "x", "--list-rules").stdout
