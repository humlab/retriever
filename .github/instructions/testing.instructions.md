---
description: "Use for documentation about Retriever's pytest suite, validation commands, and test conventions."
name: "Testing Docs"
applyTo: "docs/TESTING.md"
---
# Testing Documentation

Use this instruction when creating or editing a testing guide. Keep it focused on the tests that exist, how contributors run them, and what they validate. Preserve an existing document's structure unless the user asks for a reorganization.

## Scope

Include repository-specific test commands, test data and fixture conventions, and local validation expectations. Discuss unit, integration, or end-to-end testing only when the repository actually uses those levels. Do not invent CI behavior, test markers, test environments, or checks.

Keep local setup in developer documentation, runtime operations in operations documentation, and implementation details next to the relevant code or tests. Keep the README as a concise project entry point.

## Retriever test guidance

- Tests are under `tests/` and use pytest.
- `make test` runs the full suite; a focused run can use `uv run pytest tests/<test-file>`.
- Use `tmp_path` for test exports and generated outputs. `tests/conftest.py` provides a `caplog` fixture that captures Loguru messages.
- `pyproject.toml` configures pytest (with `src` and `scripts` on the path), Ruff, and strict mypy. `Makefile` defines test, typing, formatting, and coverage targets.
- Describe only validation commands verified against the current `Makefile` and project configuration.

## Sources

Use `tests/`, `tests/conftest.py`, `pyproject.toml`, `Makefile`, `README.md`, `src/`, and `scripts/` as the current sources of truth. Check for workflow configuration before documenting CI behavior.

Keep the guide concise and proportionate to the current suite. If a testing policy is not established, say so instead of inventing one.
