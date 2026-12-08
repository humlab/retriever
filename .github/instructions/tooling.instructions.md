---
description: "Use when changing Retriever's package configuration, Makefile, lockfile, or CI workflows."
name: "Tooling"
applyTo: "Makefile,pyproject.toml,uv.lock,.github/workflows/**,scripts/dev/**"
---
# Tooling

The project uses `uv` for dependency management and package commands. Keep `pyproject.toml` and `uv.lock` consistent when changing dependencies.

## Make targets

- `make test` runs pytest.
- `make typing` runs mypy in strict mode over `src`, `scripts` and `tests`.
- `make format` formats `src`, `scripts` and `tests` with Ruff.
- `make ruff` runs Ruff with `--fix`, so it may modify files. Use `uv run ruff check src scripts tests` for a non-mutating lint check.
- `make coverage` runs pytest with coverage reports.
- `make clean` removes generated build, test, coverage, and cache files. Do not use it to remove user data.
- `make create_corpus` runs `scripts/prepare_retriever_corpus.py` against `data/input` and writes a zip.
- `make annotate` runs `scripts/annotate_corpus.py` against `data/processed`; it needs `uv sync --extra annotate`.
- `make claude-rules` regenerates `.claude/rules/` from `.github/instructions/` with `scripts/dev/sync_claude_rules.py`; `make check-claude-rules` reports out-of-date rule files without changing them.

## AI assistant instructions

- `.github/instructions/*.instructions.md` is the only source for scoped instructions. Copilot matches them through `applyTo`. The files in `.claude/rules/` are generated from them for Claude Code (`applyTo` becomes `paths`); never edit them by hand. Run `make claude-rules` after changing a source file and commit both.
- A source file without `applyTo`, such as `github-workflow.instructions.md`, is not converted. `CLAUDE.md` tells Claude Code to read it directly.
- Skills live in `.agents/skills/`. `.claude/skills` is a symlink to that folder, so do not copy skills into `.claude/`.

Verify targets and commands against the current `Makefile` before documenting or changing them. Do not add references to hooks, graph tools, scripts, or CI workflows unless they exist and are part of the task. There are currently no CI workflows or pre-commit hooks.
