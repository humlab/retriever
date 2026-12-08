---
name: create-change-pr
description: Prepare and publish a requested Retriever change as a GitHub pull request. Use only when the user asks to create or open a pull request. Do not use for reviewing or merging pull requests.
---

# Create a Change Pull Request

Publish the requested local changes for review. A request to create a pull request authorizes the necessary branch, commit, and push steps, but does not authorize merging.

## Workflow

1. Inspect `git status --short` and the relevant diffs. Identify only the files that belong to this change; preserve unrelated work.
2. Verify the repository with `gh repo view`, then determine the base branch from repository guidance or its default branch. Do not assume a custom branch or promotion flow.
3. If the current branch is the base branch, create a focused topic branch. Do not overwrite or discard existing work.
4. Run the smallest relevant checks. For Retriever these may include `make test`, `make typing`, `uv run ruff check src scripts tests`, or `uv run ruff format --check src scripts tests`. Report only checks actually run.
5. Stage only the files for this change, create a focused commit, push the branch, and open the pull request with `gh pr create`. Use the repository's documented commit and PR conventions if present.
6. Do not merge the pull request. Report its URL, the branch and commit, and the validation results.

## Boundaries

- Do not use repository scripts or Make targets unless they exist and are verified.
- Do not use blanket staging when unrelated changes are present.
- Never publish credentials, local configuration, or unrelated files.
- If authentication, a remote, or the intended base branch cannot be verified, stop and report the blocker instead of guessing.
