import json

from conftest import FIXTURES, load_script, run_script

SKILL, SCRIPT = "api-reference-generator", "api_ref.py"
m = load_script(SKILL, SCRIPT)
API = FIXTURES / "api"
PKG = API / "shop"


def test_python_markdown():
    mods = [m.analyse_module(f, PKG, False) for f in m.python_files(PKG)]
    md = m.python_markdown(mods, "shop API")
    assert md.startswith("# shop API\n")
    assert "## `shop.cart`" in md and "### `shop.cart.Cart`" in md
    assert "def __init__" not in md  # undocumented constructor is omitted
    assert "def add(self, sku: str, qty: int = 1) -> None" in md
    assert "- `sku` (str): Stock keeping unit." in md
    assert "- `qty`: Quantity to add. Must be positive." in md
    assert "- `ValueError`: If qty is not positive." in md
    assert "#### `Cart.count` (property)" in md and "count: int" in md
    assert "- `prices` (list of float): Item prices." in md
    assert "- float: The discounted total." in md
    assert "```pycon\n>>> total([10.0, 5.0], 0.1)\n13.5\n```" in md
    assert "async def fetch(url: str, /, retries: int = 3, *args, timeout: float | None = None, **kw) -> bytes" in md
    assert "_secret" not in md and "_helper" not in md


def test_all_is_respected(tmp_path):
    (tmp_path / "mod.py").write_text('__all__ = ["b"]\n\ndef a():\n    """A."""\n\ndef b():\n    """B."""\n')
    mod = m.analyse_module(tmp_path / "mod.py", tmp_path / "mod.py", False)
    assert [i["name"] for i in mod["items"]] == ["b"]


def test_private_flag(tmp_path):
    (tmp_path / "mod.py").write_text('def _hidden():\n    """H."""\n')
    assert m.analyse_module(tmp_path / "mod.py", tmp_path / "mod.py", True)["items"][0]["name"] == "_hidden"


def test_python_coverage():
    mods = [m.analyse_module(f, PKG, False) for f in m.python_files(PKG)]
    documented, total, missing = m.python_coverage(mods)
    assert (documented, total) == (6, 8)
    assert any("Cart.clear" in x for x in missing) and any("fetch" in x for x in missing)


def test_tests_folder_skipped(tmp_path):
    (tmp_path / "pkg" / "tests").mkdir(parents=True)
    (tmp_path / "pkg" / "a.py").write_text('"""A."""\n')
    (tmp_path / "pkg" / "tests" / "test_a.py").write_text("def test_x(): pass\n")
    assert [p.name for p in m.python_files(tmp_path / "pkg")] == ["a.py"]


def test_openapi_markdown():
    spec = json.loads((API / "openapi.json").read_text())
    md = m.openapi_markdown(spec)
    assert md.startswith("# Orders API\n") and "Version: `2.1.0`" in md
    assert "### `GET /orders`" in md and "### `POST /orders`" in md and "### `DELETE /orders/{id}`" in md
    assert "| `limit` | query | integer | no | Max items (1-100) |" in md  # $ref parameter
    assert "string, one of `open`, `paid`" in md
    assert "| `sku` | string | yes | Product SKU |" in md
    assert '"quantity": 2' in md
    assert "| 422 | Validation failed |" in md  # $ref response
    assert "array of `Order`" in md
    assert "| `id` | path | string (uuid) | yes | Order id |" in md  # path-level parameter
    assert "> **Deprecated.**" in md and "`bearerAuth`: http bearer" in md


def test_openapi_problems():
    spec = json.loads((API / "openapi.json").read_text())
    documented, total, problems = m.openapi_problems(spec)
    assert (documented, total) == (1, 3)
    joined = "\n".join(problems)
    assert "DELETE /orders/{id}: no summary" in joined
    assert "parameter 'status' has no description" in joined
    assert "GET /orders: no error response documented" in joined
    assert "POST /orders: no error" not in joined


def test_resolve_handles_cycles_and_external():
    spec = {"a": {"$ref": "#/a"}}
    assert m.resolve(spec, {"$ref": "#/a"}) == {"$ref": "#/a"}
    assert m.resolve(spec, {"$ref": "other.json#/x"}) == {"$ref": "other.json#/x"}


def test_cli(tmp_path):
    out = tmp_path / "docs" / "api.md"
    r = run_script(SKILL, SCRIPT, "python", str(PKG), "--out", str(out))
    assert r.returncode == 0 and out.read_text().startswith("# shop API reference")
    chk = run_script(SKILL, SCRIPT, "python", str(PKG), "--check", "--json")
    assert chk.returncode == 1 and json.loads(chk.stdout)["coverage"] == 75.0
    assert run_script(SKILL, SCRIPT, "python", str(PKG), "--check", "--min-coverage", "70").returncode == 0
    oa = run_script(SKILL, SCRIPT, "openapi", str(API / "openapi.json"))
    assert oa.returncode == 0 and "# Orders API" in oa.stdout
    assert run_script(SKILL, SCRIPT, "openapi", str(API / "openapi.json"), "--check").returncode == 1
    bad = tmp_path / "bad.py"
    bad.write_text("def broken(:\n")
    assert run_script(SKILL, SCRIPT, "python", str(bad)).returncode == 2
    notspec = tmp_path / "x.json"
    notspec.write_text("{}")
    assert run_script(SKILL, SCRIPT, "openapi", str(notspec)).returncode == 2
    assert run_script(SKILL, SCRIPT, "python", str(tmp_path / "nope")).returncode == 2
