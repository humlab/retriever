# `.github/` — Agent Guide

Shared Retriever-specific guidance is in [`copilot-instructions.md`](copilot-instructions.md). This file indexes the task-specific instructions below.

Reusable task workflows are in `.agents/skills/`; use them only when their stated purpose matches the request.

## Instruction file index

Read the matching file before working in its area.

### Code and tooling

| File | When to read it |
|---|---|
| `instructions/coding-practices.instructions.md` | Any code change |
| `instructions/python.instructions.md` | Editing Python under `src/` |
| `instructions/test-writing.instructions.md` | Writing or changing tests under `tests/` |
| `instructions/tooling.instructions.md` | Editing `Makefile`, `pyproject.toml`, `uv.lock`, or GitHub workflows |

### Documentation

| File | When to read it |
|---|---|
| `instructions/writing-style.instructions.md` | Writing docs, comments, docstrings, issues, or pull-request text |
| `instructions/readme.instructions.md` | Editing `README.md` |
| `instructions/design.instructions.md` | Creating or editing design documentation |
| `instructions/diagrams.instructions.md` | Creating or editing Mermaid diagrams |
| `instructions/development.instructions.md` | Creating or editing developer documentation |
| `instructions/testing.instructions.md` | Creating or editing testing documentation |
| `instructions/operations.instructions.md` | Creating or editing operations documentation |

### Planning and GitHub workflow

| File | When to read it |
|---|---|
| `instructions/github-workflow.instructions.md` | Creating an issue or pull request, or preparing a commit |
| `instructions/proposal-document-structure.instructions.md` | Creating or editing documents under `docs/proposals/` |
| `instructions/proposal-writing-guide.instructions.md` | Writing or updating a proposal |
| `instructions/phase-plan.instructions.md` | Creating or updating a phased implementation plan |
| `instructions/task-plan.instructions.md` | Creating or updating a task plan for one phase |
