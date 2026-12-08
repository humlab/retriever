# Retriever – Agent Guide

Retriever is a Python 3.15+ command-line project with two tools:

- `scripts/prepare_retriever_corpus.py` turns Retriever text exports into a plain-text article corpus and metadata indexes.
- `scripts/annotate_corpus.py` turns any corpus of `.txt` documents into a dehyphenated, part-of-speech tagged VRT corpus.

It is not an installable package. Library modules sit flat in `src/`, the commands are Typer scripts in `scripts/`, and tests are in `tests/`. `pyproject.toml` puts `src` and `scripts` on the import path for pytest, mypy and Ruff. See `README.md` for usage and output paths.

## Workflow commands

- `uv sync` — base install; `uv sync --extra annotate` adds Stanza, torch and nltk for the annotation pipeline.
- `make test` — full pytest suite; `uv run pytest tests/<module>_test.py` for a focused run.
- `make typing` — strict mypy over `src`, `scripts` and `tests`.
- `uv run ruff check src scripts tests` — lint without changing files (`make ruff` applies fixes; `make format` formats).
- Run the targeted tests for the changed area before finishing, and `make typing` when Python code changed.

## Documentation and code

- Current code, configuration and the `Makefile` decide how the system behaves. If a document disagrees with them, follow the code and report the difference.
- Proposals in `docs/proposals/` describe planned or past design work, not current behavior.
- When completing work tracked by a task or phase plan, update its progress tracker, checklist and status in the same change.

## Writing

- Use plain, concrete, behavior-first language in code comments, docstrings, documentation, commit messages and PR text. For example: `Reads one VRT file per document.`, not `Handles corpus artifacts.`
- The full rules are in `.claude/rules/writing-style.md`.

## Code conventions

- Line length ≤ 140 characters; Ruff formatting with double quotes; type hints everywhere (strict mypy).
- `loguru.logger` for logging; use the shared `-v`/`-vv` handling in `src/logs.py`.
- Import the optional `annotate` dependencies only where the annotation pipeline needs them, so the base install keeps working.

## AI assistant instructions

- Scoped rules: `.github/instructions/*.instructions.md` is the source. `.claude/rules/` is generated from it (`applyTo` becomes `paths`). Edit only the sources, then run `make claude-rules`; `make check-claude-rules` reports drift.
- `.github/instructions/github-workflow.instructions.md` has no `applyTo` because it applies to a task, not to files, so it is not converted. Read it directly before creating an issue or pull request, or preparing a commit.
- `.github/AGENTS.md` indexes all instruction files.
- Skills live in `.agents/skills/`; `.claude/skills` is a symlink to that folder.
