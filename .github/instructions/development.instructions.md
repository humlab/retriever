---
description: "Use for developer documentation about setting up, changing, and validating Retriever."
name: "Development Docs"
applyTo: "docs/DEVELOPMENT.md"
---
# Development Docs

## Purpose

- Use this instruction when editing `docs/DEVELOPMENT.md` or other developer-facing documentation.
- Keep `docs/DEVELOPMENT.md` focused on how contributors set up, understand, modify, validate, and extend the codebase during day-to-day development.
- Write for developers working on the repository, not for operators of deployed environments.
- Treat the current repository structure, configuration, scripts, tool definitions, and documented development conventions as the primary source of truth.
- Preserve an existing document's structure unless the user requests reorganization.

## What belongs in `docs/DEVELOPMENT.md`

- Development purpose and intended audience
- Prerequisites and required tools
- Local setup and bootstrap steps
- Local configuration needed for development
- Project structure and code organization
- Common development commands
- Coding conventions and repository-specific practices
- Linting, formatting, type-checking, and other code quality checks
- Local validation workflow before commit or pull request
- Database or migration workflow, if relevant to development
- Debugging and troubleshooting guidance for common development issues
- Pointers to related design, testing, and operations documentation

## What does not belong in `docs/DEVELOPMENT.md`

- Full production deployment or release procedures
- Runtime operations, rollback, backup, or incident procedures
- High-level architecture rationale that belongs in design documentation
- Exhaustive command-line option reference that belongs in the README or command help
- Exhaustive unit-test theory or detailed test-case catalogs
- General Git or Python tutorials unrelated to repository-specific workflow

Those topics belong in operations documentation, design/architecture documentation, testing documentation, generated API documentation, or code-level documentation.

## Scope boundaries

- `docs/DEVELOPMENT.md`: contributor workflow, local setup, repository conventions, common commands, and day-to-day development practices
- `docs/OPERATIONS.md`: runtime environments, deployment, release flow, verification, rollback, recovery, and operational dependencies
- `docs/DESIGN.md`: architecture, major design decisions, system structure, and rationale
- `docs/TESTING.md`: test strategy, test levels, quality goals, and repository-specific testing guidance
- `README.md`: short project overview and entry-point links, not the full developer guide

## Writing rules

- Keep the document scoped, concise, and practical.
- Include enough detail for a contributor to set up the project, run it locally, validate changes, and follow expected repository practices without unnecessary background reading.
- Prefer concrete repository-specific wording: commands, scripts, file paths, config files, tools, and validation steps.
- Prefer short sections, concrete bullets, and explicit procedures over long narrative prose.
- Avoid repeating information already defined in scripts, config, workflow files, or tool configuration when a short explanation plus a reference is enough.
- Distinguish one-time setup from day-to-day development workflow.
- Distinguish local development configuration from runtime or deployment configuration.
- Distinguish developer validation steps from CI pipeline behavior.
- Keep repository-specific conventions explicit when they differ from standard Python practice.
- Include commands only when they are part of the supported development workflow.
- Every section should answer a real developer question related to setup, editing, validating, debugging, or contributing.
- If a section does not support developer action, shorten it or remove it.
- When a process is intentionally not defined yet, keep the section present and mark it clearly as `TBD` instead of inventing process.
- Use repository-specific commands and paths verified in the current files; distinguish local workflow from CI behavior.

## Concision and size expectations

- Keep `docs/DEVELOPMENT.md` proportionate to this small Python package and useful as a day-to-day contributor guide.
- Prefer concise instructions and verified commands over a fixed word count.
- If detailed guidance is needed, move it into a focused companion document and link to it.

## Recommended section shape

- Purpose
- Audience and scope
- Prerequisites
- Local setup
- Local configuration
- Project structure
- Common development commands
- Code quality checks
- Development workflow
- Database and migration workflow
- Debugging and troubleshooting
- Related documents

## Sources to trust

- `README.md`
- `pyproject.toml`
- `uv.lock`
- `.python-version`
- `Makefile`
- `src/`
- `scripts/`
- `tests/`

Verify development claims against current scripts, config, tool definitions, and repository structure before documenting them.