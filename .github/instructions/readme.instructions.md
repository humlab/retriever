---
description: "Use when editing the root README.md. Keep it a concise guide to Retriever and its CLI."
applyTo: "README.md"
---
# README Instructions

## Purpose and scope

- Use `README.md` as the entry point for Retriever: explain what it processes, how to install and run it, and where output is written.
- Keep detailed implementation notes out of the README. Link to other project documentation only when it exists and is authoritative.
- Preserve the existing organization unless the user asks for a broader rewrite.

## Content

- Verify Python support, dependency setup, CLI options, defaults, and output paths against `pyproject.toml`, `scripts/`, `src/`, and the current tests.
- Keep examples runnable from a clean checkout with `uv run python scripts/<name>.py`. Say when a command needs the optional `annotate` extra.
- Avoid describing API, service, deployment, or operational features that are not part of this CLI project.
- Keep development commands aligned with `Makefile` and the test configuration.

## Writing

- Use direct, factual wording and explain user-visible behavior before implementation detail.
- Keep sections short and scannable; add links or a table of contents only when they help readers.
- Do not duplicate long development or testing instructions when a concise command and link are enough.
