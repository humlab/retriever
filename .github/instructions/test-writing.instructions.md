---
description: "Use when adding or changing pytest tests in Retriever."
name: "Test Writing"
applyTo: "tests/**/*.py"
---
# Test Writing

The test suite is under `tests/`. Use `make test` for the full suite and `uv run pytest tests/<test-file>` for a focused run.

## Fixtures and test data

- Use pytest's `tmp_path` for input exports and generated output. Avoid writing test artifacts into the repository's `data/` directories.
- Reuse the `caplog` fixture from `tests/conftest.py` to capture Loguru messages; it bridges Loguru records into pytest's log capture.
- Use `monkeypatch` for module constants or environment changes, and restore them through the fixture rather than changing global state permanently.
- Build small representative export text inline or in a focused fixture. Use pandas DataFrames for assertions about corpus/index data.
- Keep each test's setup limited to the behavior it exercises. Prefer explicit assertions on output, errors, or logged warnings over broad snapshots.

## Placement and style

- Add tests for behavior changes and regressions in the test module that covers the affected behavior. Test modules are named after the module or script they cover, for example `tests/vrt_test.py` for `src/vrt.py` and `tests/prepare_retriever_corpus_test.py` for `scripts/prepare_retriever_corpus.py`.
- Name new test modules `<module>_test.py`, as the existing tests do.
- Tests that need the optional `annotate` extra (Stanza, torch, nltk) or downloaded models must skip cleanly when these are missing; use `pytest.importorskip` at module level, as `tests/tokenization_test.py` does.
- Test boundary and malformed-input cases when they affect parsing or output. Assert the relevant exception or warning rather than allowing failures to be swallowed.
- Keep tests isolated. Do not rely on real Retriever exports, the current working directory, timestamps, or prior test output.
