---
description: "Use when changing Retriever's package configuration, Makefile, lockfile, or CI workflows."
name: "Tooling"
applyTo: "Makefile,pyproject.toml,uv.lock,.github/workflows/**"
---
# Tooling

The project uses `uv` for dependency management and package commands. Keep `pyproject.toml` and `uv.lock` consistent when changing dependencies.

## Make targets

- `make test` runs pytest.
- `make typing` runs mypy in strict mode over `src` and `tests`.
- `make format` formats `src` and `tests` with Ruff.
- `make ruff` runs Ruff with `--fix`, so it may modify files. Use `uv run ruff check src tests` for a non-mutating lint check.
- `make coverage` runs pytest with coverage reports.
- `make clean` removes generated build, test, coverage, and cache files. Do not use it to remove user data.
- `make create_corpus` runs the CLI against `data/input`.

Verify targets and commands against the current `Makefile` before documenting or changing them. Do not add references to hooks, graph tools, scripts, or CI workflows unless they exist and are part of the task.
