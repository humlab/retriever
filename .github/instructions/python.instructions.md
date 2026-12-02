---
description: "Use for Python package and CLI work in Retriever."
name: "Python"
applyTo: "src/**/*.py"
---
# Python

Retriever is a Python package under `src/retriever/`. The command-line entry point is `retriever.create_corpus:cli`, declared in `pyproject.toml`.

## Project conventions

- Keep package code in `src/retriever/`; add a module only when it gives a clear responsibility boundary.
- Follow the existing typed, function-oriented style. `pyproject.toml` enables strict mypy checking for `src` and `tests`.
- Use the dependencies and versions declared in `pyproject.toml`; update the lockfile with the project package manager when dependencies change.
- Follow Ruff's configured formatting and lint rules. The configured line length is 140 characters and formatted strings use double quotes.
- Use the existing `loguru` logging and exception patterns. Report failures clearly; do not silently skip malformed input or claim successful output when processing failed.
- Treat export parsing and corpus output behavior as user-facing CLI behavior. Keep the README accurate when changing commands, options, or generated files.

## Validation

- Run focused tests with `uv run pytest <test-file>`.
- Run the full suite with `make test`.
- Run strict type checking with `make typing` and lint checks with `uv run ruff check src tests` when the change affects Python code.
