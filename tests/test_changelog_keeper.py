import datetime as dt
import json
import shutil

from conftest import FIXTURES, load_script, run_script

SKILL, SCRIPT = "changelog-keeper", "changelog_lint.py"
m = load_script(SKILL, SCRIPT)
CL = FIXTURES / "changelog"
TODAY = dt.date(2026, 11, 1)


def checks(findings, severity=None):
    return {f["check"] for f in findings if severity is None or f["severity"] == severity}


def test_good_changelog_is_clean():
    assert m.lint((CL / "good.md").read_text(), TODAY) == []


def test_bad_changelog_errors():
    found = m.lint((CL / "bad.md").read_text(), TODAY)
    errors = checks(found, "error")
    assert {
        "unreleased-position",
        "section-type",
        "version-format",
        "date-format",
        "section-duplicate",
        "version-duplicate",
        "date-missing",
    } <= errors
    warnings = checks(found, "warning")
    assert {"version-brackets", "section-empty", "uncategorized", "link-orphan", "link-missing"} <= warnings


def test_order_and_future_dates():
    text = """# Changelog
keepachangelog
## [Unreleased]
## [1.0.0] - 2026-01-01
### Added
- a
## [1.2.0] - 2027-01-01
### Added
- b
"""
    found = m.lint(text, TODAY)
    assert {"version-order", "date-order"} <= checks(found, "error")
    assert "date-future" in checks(found, "warning")


def test_yanked_and_prerelease():
    text = """# Changelog
keepachangelog
## [Unreleased]
## [2.0.0-rc.1] - 2026-03-01 [YANKED]
## [1.9.0] - 2026-02-01
### Fixed
- x
[Unreleased]: u
[2.0.0-rc.1]: u
[1.9.0]: u
"""
    assert m.lint(text, TODAY) == []
    assert m.semver_key("1.0.0") > m.semver_key("1.0.0-rc.2") > m.semver_key("1.0.0-rc.1") > m.semver_key("1.0.0-beta")
    assert m.semver_key("1.0") is None and m.semver_key("01.0.0") is None


def test_suggest_bump():
    assert m.suggest_bump((CL / "good.md").read_text())["next"] == "1.2.0"
    assert m.suggest_bump((CL / "breaking.md").read_text())["next"] == "3.0.0"
    zero = "## [Unreleased]\n### Removed\n- x\n## [0.4.2] - 2026-01-01\n### Fixed\n- y\n"
    s = m.suggest_bump(zero)
    assert s["next"] == "0.5.0" and "0.x" in s["reason"]
    patch = "## [Unreleased]\n### Fixed\n- x\n## [1.0.0] - 2026-01-01\n### Added\n- y\n"
    assert m.suggest_bump(patch)["next"] == "1.0.1"
    empty = "## [Unreleased]\n## [1.0.0] - 2026-01-01\n"
    assert m.suggest_bump(empty)["next"] is None


def test_release_moves_entries_and_links():
    new, notes = m.release((CL / "good.md").read_text(), "auto", "2026-11-28")
    assert "## [Unreleased]\n\n## [1.2.0] - 2026-11-28\n\n### Added" in new
    assert "[Unreleased]: https://github.com/example/tool/compare/v1.2.0...HEAD" in new
    assert "[1.2.0]: https://github.com/example/tool/compare/v1.1.0...v1.2.0" in new
    assert any("auto version 1.2.0" in n for n in notes)
    assert m.lint(new, dt.date(2026, 12, 1)) == []


def test_release_refusals():
    text = (CL / "good.md").read_text()
    for version in ("1.1.0", "1.0.5", "abc"):
        try:
            m.release(text, version, "2026-11-28")
        except ValueError:
            pass
        else:
            raise AssertionError(version)
    try:
        m.release("## [Unreleased]\n## [1.0.0] - 2026-01-01\n", "1.1.0", "2026-11-28")
    except ValueError as exc:
        assert "no entries" in str(exc)


def test_cli(tmp_path):
    good = run_script(SKILL, SCRIPT, str(CL / "good.md"), "--today", "2026-11-01")
    assert good.returncode == 0
    bad = run_script(SKILL, SCRIPT, str(CL / "bad.md"), "--json")
    assert bad.returncode == 1 and json.loads(bad.stdout)["failing"] >= 7
    bump = run_script(SKILL, SCRIPT, str(CL / "breaking.md"), "--suggest-bump", "--json")
    assert json.loads(bump.stdout)["bump"] == "major"
    target = tmp_path / "CHANGELOG.md"
    shutil.copy(CL / "good.md", target)
    preview = run_script(SKILL, SCRIPT, str(target), "--release", "1.2.0", "--date", "2026-11-28")
    assert preview.returncode == 0 and "## [1.2.0] - 2026-11-28" in preview.stdout
    assert "## [1.2.0]" not in target.read_text()  # preview does not write
    written = run_script(SKILL, SCRIPT, str(target), "--release", "1.2.0", "--date", "2026-11-28", "--write")
    assert written.returncode == 0 and "## [1.2.0] - 2026-11-28" in target.read_text()
    again = run_script(SKILL, SCRIPT, str(target), "--release", "1.2.0", "--date", "2026-11-28")
    assert again.returncode == 1 and "refused" in again.stderr
    assert run_script(SKILL, SCRIPT, str(target), "--release", "1.3.0", "--date", "28/11/2026").returncode == 2
    assert run_script(SKILL, SCRIPT, str(tmp_path / "missing.md")).returncode == 2
