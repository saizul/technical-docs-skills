---
name: code-sample-tester
description: Test the code samples in Markdown docs - extract every fenced code block and syntax-check Python (compile), pycon sessions, bash/sh/zsh (bash -n, no execution), console blocks with $ prompts, JSON and TOML, flag risky shell (curl | sh, sudo, rm -rf ~, chmod 777) and angle-bracket placeholders that break shells, and optionally run Python blocks in a subprocess with isolated mode, a temporary directory, a minimal environment and a timeout. Supports skip, expect-error and continue markers so samples can build on each other. Use when the user asks to test, verify or validate the code examples in a README, tutorial or docs, after an API change that may break examples, when users report that copy-pasted snippets fail, or to add a docs-sample check to CI.
license: MIT
compatibility: Python 3.8+ standard library only (TOML needs 3.11+). Uses bash or sh for shell syntax checks. Executes code only with --run.
metadata:
  author: Saizul Amin
  version: "0.1.0"
---

# Code sample tester

Broken examples are the fastest way to lose a reader. Check syntax for every block by
default; run Python blocks only when the user asks and the docs are trusted.

Paths below are relative to this skill's folder (in Claude Code: `${CLAUDE_SKILL_DIR}`).

## When to use

- "Do the examples in our README still work?", "test the code in docs/"
- After renaming functions, CLI flags or config keys
- An issue says "the snippet in the tutorial fails"
- A CI step that keeps samples valid

## When not to use

- Docstring examples inside Python source: `python -m doctest` or `pytest --doctest-modules`
- Full end-to-end tutorials that need services, credentials or network: run them in CI with
  real fixtures, or use a dedicated tool (pytest-examples, mdsh, cram)
- Untrusted Markdown (pull requests from strangers, downloaded docs): syntax-check only, never `--run`

## Workflow

1. **Syntax-check everything (safe, executes nothing).**
   ```bash
   python3 scripts/check_code_blocks.py README.md docs/
   python3 scripts/check_code_blocks.py docs/ --json
   python3 scripts/check_code_blocks.py docs/ --lang python,bash --strict
   ```
   `--strict` also fails blocks with no language on the fence. Exit 1 = a block failed.
2. **Fix failures in the docs, not in the checker.** For each `FAIL`, read the block and the
   current code or CLI (`--help`, source, changelog) and correct the sample. Typical causes
   and fixes: [references/markers-and-fixes.md](references/markers-and-fixes.md).
   - `<your-token>` style placeholders in shell: use `"$API_TOKEN"` with an `export` line, or
     move the placeholder into a comment.
   - Output pasted into a `bash` block: switch to a `console` block with `$ ` prompts, or a
     separate `text` block for output.
   - Pseudo-code or fragments: mark them `<!-- code-test: skip -->` and say why in the text.
3. **Review the hints.** `curl | sh`, `sudo`, `rm -rf ~` and disabled TLS checks are not
   errors, but each one deserves a sentence explaining the risk or a safer alternative.
4. **Run Python samples only with permission.** Ask first, and prefer a container or CI:
   ```bash
   python3 scripts/check_code_blocks.py docs/ --run --timeout 10
   ```
   Each block runs as `python -I` in a fresh temporary directory with a minimal environment
   and stdin closed. This limits accidents (stray files, env leaks) but is not a security
   sandbox: the code can still use the network and read files. Shell blocks are never executed.
5. **Chain dependent samples** with `<!-- code-test: continue -->` (prepends the previous
   passing Python block of the same file), and document intentional errors with
   `<!-- code-test: expect-error -->`.
6. **Re-run** and report counts. Suggest the CI step:
   ```yaml
   - run: python3 path/to/check_code_blocks.py README.md docs/ --strict
   ```

## Output

```text
docs/quickstart.md:42: FAIL [python] SyntaxError: invalid syntax (block line 3)
docs/install.md:12: FAIL [console] syntax error near unexpected token `newline' (hint: <placeholder> text ...)
docs/install.md:20: OK   [sh]
    hint: pipes a download into a shell
38 block(s): 33 ok, 2 failed, 3 skipped (syntax check, nothing executed)

Fixed both samples (diff below); kept the curl | sh line and added a "download and inspect first" alternative.
```
