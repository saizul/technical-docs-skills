import http.server
import json
import threading

import pytest

from conftest import FIXTURES, load_script, run_script

SKILL, SCRIPT = "docs-link-checker", "check_links.py"
m = load_script(SKILL, SCRIPT)
LINKS = FIXTURES / "links"


def kinds(findings):
    return sorted((f["kind"], f["link"]) for f in findings)


@pytest.mark.parametrize(
    "heading,slug",
    [
        ("Installation", "installation"),
        ("API `v2` (beta)", "api-v2-beta"),
        ("What's new?", "whats-new"),
        ("C++ & Rust", "c--rust"),
        ("[Linked](x.md) heading", "linked-heading"),
        ("snake_case_name", "snake_case_name"),
        ("Ünïcode Straße", "ünïcode-straße"),
    ],
)
def test_slugify(heading, slug):
    assert m.slugify(heading) == slug


def test_duplicate_and_setext_anchors():
    anchors = m.anchors_of((LINKS / "docs" / "guide.md").read_text())
    assert {"guide", "installation", "setup-steps", "setup-steps-1", "api-v2-beta", "custom-anchor"} <= anchors
    assert "setext-heading" in anchors


def test_fixture_findings():
    checker = m.Checker(LINKS, [])
    findings = checker.check_file(LINKS / "README.md")
    got = kinds(findings)
    assert ("missing-anchor", "docs/guide.md#instalation") in got
    assert ("missing-file", "docs/missing.md") in got
    assert ("case-mismatch", "docs/GUIDE.md") in got
    assert ("missing-anchor", "#no-such-heading") in got
    assert ("undefined-reference", "[nope]") in got
    assert ("missing-file", "img/missing.png") in got
    assert ("unused-reference", "docs/guide.md") in got
    # valid ones are not reported
    links = {f["link"] for f in findings}
    for ok in (
        "docs/guide.md#installation",
        "docs/guide.md#setup-steps-1",
        "docs/guide.md#api-v2-beta",
        "docs/guide.md#custom-anchor",
        "docs/",
        "LICENSE",
        "#usage",
        "/docs/guide.md",
        "docs/file%20with%20space.md",
        "img/badge.svg",
    ):
        assert ok not in links, ok
    # code, inline code and comments are ignored
    assert not any("inside-fence" in x or "inline-code" in x or "commented-out" in x for x in links)
    assert len([f for f in findings if f["severity"] == "error"]) == 6
    # external links collected but not requested
    assert list(checker.external) == ["https://example.com/page"]


def test_did_you_mean_hint():
    findings = m.Checker(LINKS, []).check_file(LINKS / "README.md")
    msg = next(f["message"] for f in findings if f["link"].endswith("#instalation"))
    assert "did you mean #installation" in msg


def test_ignore_pattern():
    findings = m.Checker(LINKS, [r"missing"]).check_file(LINKS / "README.md")
    assert not any("missing" in f["link"] for f in findings)


def test_extract_nested_badge_and_titles():
    links, uses, defs = m.extract('[![b](img.svg)](page.md "Title") and [x](<a b.md>) [y](f(1).md)\n')
    dests = sorted(d for _, _, d, _ in links)
    assert dests == ["a b.md", "f(1).md", "img.svg", "page.md"]


def test_cli_exit_codes_and_json():
    bad = run_script(SKILL, SCRIPT, ".", "--json", cwd=LINKS)
    assert bad.returncode == 1
    data = json.loads(bad.stdout)
    assert data["errors"] == 6 and data["warnings"] == 1 and data["external_checked"] is False
    good = run_script(SKILL, SCRIPT, "good", cwd=LINKS)
    assert good.returncode == 0 and "0 error(s)" in good.stdout
    strict = run_script(
        SKILL, SCRIPT, "README.md", "--strict", "--ignore", "missing|GUIDE|nope|instalation|no-such", cwd=LINKS
    )
    assert strict.returncode == 1  # only the unused reference warning left
    relaxed = run_script(SKILL, SCRIPT, "README.md", "--ignore", "missing|GUIDE|nope|instalation|no-such", cwd=LINKS)
    assert relaxed.returncode == 0
    missing = run_script(SKILL, SCRIPT, "does-not-exist")
    assert missing.returncode == 2


def test_exclude(tmp_path):
    (tmp_path / "vendor").mkdir()
    (tmp_path / "vendor" / "x.md").write_text("[a](nope.md)\n")
    (tmp_path / "ok.md").write_text("# Ok\n[self](#ok)\n")
    r = run_script(SKILL, SCRIPT, str(tmp_path), "--exclude", "vendor")
    assert r.returncode == 0


class _Handler(http.server.BaseHTTPRequestHandler):
    def do_HEAD(self):
        if self.path == "/ok":
            self.send_response(200)
        elif self.path == "/head-not-allowed":
            self.send_response(405)
        else:
            self.send_response(404)
        self.end_headers()

    def do_GET(self):
        self.send_response(200 if self.path in ("/ok", "/head-not-allowed") else 404)
        self.end_headers()

    def log_message(self, *args):
        pass


def test_external_opt_in(tmp_path):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        md = tmp_path / "ext.md"
        md.write_text(f"[a]({base}/ok) [b]({base}/gone) [c]({base}/head-not-allowed) [d](http://127.0.0.1:1/x)\n")
        offline = run_script(SKILL, SCRIPT, str(md))
        assert offline.returncode == 0 and "4 external skipped" in offline.stdout
        online = run_script(SKILL, SCRIPT, str(md), "--external", "--timeout", "3", "--json")
        data = json.loads(online.stdout)
        got = {(f["kind"], f["link"].rsplit("/", 1)[-1]) for f in data["findings"]}
        assert got == {("external-broken", "gone"), ("external-error", "x")}
        assert online.returncode == 1
    finally:
        server.shutdown()
