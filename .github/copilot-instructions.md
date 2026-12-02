# Retriever — AI Coding Instructions

Retriever is a Python 3.15+ command-line package. Its importable code lives in `src/retriever/`, its CLI entry point is `retriever.create_corpus:cli`, and its tests live in `tests/`.

Use the project files as the source of truth:

- `pyproject.toml` defines Python support, dependencies, and Ruff and mypy settings.
- `Makefile` defines the supported test, typing, formatting, and coverage targets.
- `README.md` documents installation and CLI usage.
- `.github/AGENTS.md` indexes the task-specific instructions in `.github/instructions/`.
- `.agents/skills/` contains reusable workflows for specific writing, planning, and GitHub tasks; follow one only when it matches the request.

Do not assume repository-specific commands or infrastructure from another project exists here. Verify commands and paths against this repository before documenting or using them.
