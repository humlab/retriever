---
description: "Use for Python library and command-line script work in Retriever."
name: "Python"
applyTo: "src/**/*.py,scripts/**/*.py"
---
# Python

Retriever is not an installable package. Library modules sit flat in `src/` and import each other by module name (`from vrt import ...`). Commands are Typer scripts in `scripts/` run with `uv run python scripts/<name>.py`. `pyproject.toml` puts `src` and `scripts` on the path for pytest, mypy and Ruff.

## Project conventions

- Keep reusable logic in `src/` and keep scripts in `scripts/` thin: argument parsing, logging setup and calls into `src/`. Add a module only when it gives a clear responsibility boundary.
- Follow the existing typed, function-oriented style. `make typing` runs strict mypy over `src`, `scripts` and `tests`.
- Use the dependencies and versions declared in `pyproject.toml`; update `uv.lock` with `uv` when dependencies change. Stanza, torch and nltk are in the optional `annotate` extra: import them only where the annotation pipeline needs them, so the base install keeps working.
- Follow Ruff's configured formatting and lint rules. The configured line length is 140 characters and formatted strings use double quotes.
- Use the existing `loguru` logging and exception patterns, and the shared `-v`/`-vv` handling in `src/logs.py`. Report failures clearly; do not silently skip malformed input or claim successful output when processing failed.
- Treat export parsing, corpus output, VRT output and index files as user-facing behavior. Keep the README accurate when changing commands, options, or generated files.

## Validation

- Run focused tests with `uv run pytest <test-file>`.
- Run the full suite with `make test`.
- Run strict type checking with `make typing` and lint checks with `uv run ruff check src scripts tests` when the change affects Python code.
