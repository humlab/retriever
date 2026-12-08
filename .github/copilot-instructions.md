# Retriever — AI Coding Instructions

Retriever is a Python 3.15+ command-line project. It is not an installable package: library modules sit flat in `src/`, the commands are scripts in `scripts/` (`prepare_retriever_corpus.py` builds the article corpus, `annotate_corpus.py` builds the part-of-speech tagged VRT corpus), and tests live in `tests/`. `pyproject.toml` puts `src` and `scripts` on the import path for pytest and mypy.

Use the project files as the source of truth:

- `pyproject.toml` defines Python support, dependencies, and Ruff and mypy settings.
- `Makefile` defines the supported test, typing, formatting, and coverage targets.
- `README.md` documents installation and CLI usage.
- `.github/AGENTS.md` indexes the task-specific instructions in `.github/instructions/`.
- `.agents/skills/` contains reusable workflows for specific writing, planning, and GitHub tasks; follow one only when it matches the request. `.claude/skills` links to the same folder.
- `.claude/rules/` is generated from `.github/instructions/` by `make claude-rules`. Edit only the sources.

Do not assume repository-specific commands or infrastructure from another project exists here. Verify commands and paths against this repository before documenting or using them.
