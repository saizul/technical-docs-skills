# Markers and common fixes

## Languages

| Fence | Check |
| --- | --- |
| `python`, `py`, `python3` | `compile()`; with `--run`, executed |
| `pycon` | `>>>` and `...` lines compiled as one session (output lines ignored) |
| `bash`, `sh`, `shell`, `zsh` | `bash -n` (or `sh -n`), never executed |
| `console`, `shell-session`, `terminal` | lines starting with `$ ` (and their `\` continuations) are checked as shell |
| `json` | `json.loads` (no comments or trailing commas allowed) |
| `toml` | `tomllib.loads` (Python 3.11+) |
| anything else | skipped and listed |

`zsh` blocks are checked with bash syntax; zsh-only syntax may be reported. Use `<!-- code-test: skip -->` then.

## Markers

Put the marker on the line before the fence (blank lines between are allowed), or in the
info string:

````markdown
<!-- code-test: skip -->
```python
pseudo code here
```

```python skip
also skipped
```

<!-- code-test: expect-error -->
```python
1 / 0          # the text explains this error
```

```python
client = make_client()
```

<!-- code-test: continue -->
```python
client.send("hi")   # runs with the previous block prepended
```
````

## Common failures

| Symptom | Fix |
| --- | --- |
| `syntax error near unexpected token 'newline'` on `<your-key>` | `export API_KEY="your-key"`, then use `"$API_KEY"` |
| Shell output mixed with commands | `console` block with `$ ` prompts, or a separate `text` block |
| `SyntaxError` on `...` placeholder lines in Python | `...` is valid alone; `foo(...)` is too, but `x = ` is not; complete the line or skip |
| JSON with comments | use `jsonc` as the language (skipped) or remove comments |
| Python 2 `print x` | `print(x)` |
| A Python block needs a variable from an earlier block | add `<!-- code-test: continue -->` |
| `ModuleNotFoundError` with `--run` | install the project in the environment that runs the checker, or skip the block |
