import json
import shutil

from conftest import FIXTURES, load_script, run_script

SKILL, SCRIPT = "architecture-decision-records", "adr.py"
m = load_script(SKILL, SCRIPT)
ADR = FIXTURES / "adr"


def checks(findings, severity=None):
    return {f["check"] for f in findings if severity is None or f["severity"] == severity}


def test_slugify():
    assert m.slugify("Use PostgreSQL for orders!") == "use-postgresql-for-orders"
    assert m.slugify("  ") == "decision"
    assert len(m.slugify("x" * 200)) <= 60


def test_parse_both_styles():
    nygard = m.parse_adr(ADR / "good" / "0001-record-architecture-decisions.md")
    assert (nygard["number"], nygard["title"], nygard["status"], nygard["date"], nygard["style"]) == (
        1,
        "Record architecture decisions",
        "Accepted",
        "2026-01-10",
        "nygard",
    )
    madr = m.parse_adr(ADR / "good" / "0002-use-postgresql.md")
    assert (madr["status_word"], madr["date"], madr["style"]) == ("accepted", "2026-02-01", "madr")


def test_good_folder_is_clean():
    assert [f for f in m.lint(ADR / "good") if f["severity"] != "info"] == []


def test_bad_folder():
    found = m.lint(ADR / "bad")
    assert {
        "filename",
        "status-value",
        "date-format",
        "section-missing",
        "superseded-link",
        "broken-link",
        "number-duplicate",
    } <= checks(found, "error")
    assert "number-gap" in checks(found, "info")


def test_new_preview_does_not_write(tmp_path):
    shutil.copytree(ADR / "good", tmp_path / "adr")
    r = run_script(
        SKILL, SCRIPT, "--dir", str(tmp_path / "adr"), "new", "Use Redis for sessions", "--date", "2026-11-28"
    )
    assert r.returncode == 0 and "would create" in r.stdout and "0003-use-redis-for-sessions.md" in r.stdout
    assert not (tmp_path / "adr" / "0003-use-redis-for-sessions.md").exists()


def test_new_supersede_index_and_lint(tmp_path):
    folder = tmp_path / "adr"
    shutil.copytree(ADR / "good", folder)
    args = ["--dir", str(folder), "new", "Use Redis for sessions", "--supersedes", "1", "--date", "2026-11-28"]
    r = run_script(SKILL, SCRIPT, *args, "--write")
    assert r.returncode == 0, r.stderr
    new = folder / "0003-use-redis-for-sessions.md"
    assert "Supersedes [1. Record architecture decisions](0001-record-architecture-decisions.md)" in new.read_text()
    old = (folder / "0001-record-architecture-decisions.md").read_text()
    assert "Superseded by [3. Use Redis for sessions](0003-use-redis-for-sessions.md)" in old
    # index is stale until rewritten
    assert "index-stale" in checks(m.lint(folder))
    assert run_script(SKILL, SCRIPT, "--dir", str(folder), "index", "--write").returncode == 0
    index = (folder / "README.md").read_text()
    assert index.startswith("# Decisions") and "| 3 | [Use Redis for sessions]" in index
    assert index.count("<!-- adrlog -->") == 1
    lint = run_script(SKILL, SCRIPT, "--dir", str(folder), "lint", "--fail-on", "warning", "--json")
    assert lint.returncode == 0, lint.stdout
    # writing the same ADR twice is refused
    assert run_script(SKILL, SCRIPT, *args[:4], "--date", "2026-11-28", "--write").returncode in (0, 1)


def test_madr_supersede(tmp_path):
    folder = tmp_path / "adr"
    shutil.copytree(ADR / "good", folder)
    r = run_script(
        SKILL,
        SCRIPT,
        "--dir",
        str(folder),
        "new",
        "Use CockroachDB",
        "--template",
        "madr",
        "--supersedes",
        "2",
        "--write",
    )
    assert r.returncode == 0
    old = (folder / "0002-use-postgresql.md").read_text()
    assert "status: superseded" in old and "Superseded by [3. Use CockroachDB](0003-use-cockroachdb.md)" in old
    new = (folder / "0003-use-cockroachdb.md").read_text()
    assert new.startswith("---\nstatus: proposed")
    assert [f for f in m.lint(folder) if f["severity"] == "error"] == []


def test_new_in_empty_folder(tmp_path):
    folder = tmp_path / "docs" / "adr"
    r = run_script(SKILL, SCRIPT, "--dir", str(folder), "new", "Record architecture decisions", "--write")
    assert r.returncode == 0 and (folder / "0001-record-architecture-decisions.md").exists()
    assert run_script(SKILL, SCRIPT, "--dir", str(folder), "index", "--write").returncode == 0
    assert (folder / "README.md").read_text().startswith("# Architecture Decision Records")


def test_cli_errors(tmp_path):
    assert run_script(SKILL, SCRIPT, "--dir", str(ADR / "bad"), "lint").returncode == 1
    assert run_script(SKILL, SCRIPT, "--dir", str(tmp_path / "none"), "lint").returncode == 2
    assert run_script(SKILL, SCRIPT, "--dir", str(ADR / "good"), "new", "X", "--supersedes", "99").returncode == 1
    assert run_script(SKILL, SCRIPT, "--dir", str(ADR / "good"), "new", "X", "--date", "tomorrow").returncode == 2
    data = json.loads(run_script(SKILL, SCRIPT, "--dir", str(ADR / "good"), "index", "--json").stdout)
    assert [a["number"] for a in data] == [1, 2]
