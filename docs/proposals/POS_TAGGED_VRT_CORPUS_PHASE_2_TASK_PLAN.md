# Phase 2 Task Plan: Indexed Runs And Run Reporting

## Phase Summary

**Goal:** Reconcile every run against the selected index rows and report what happened to each one.

**Readiness:** Validated. **Status:** Implemented on 2026-12-09; evidence is in Implementation Evidence below.

**Sources:** [Proposal](POS_TAGGED_VRT_CORPUS.md) (`P-AC-1`, `P-AC-2`, `P-AC-4`, `P-AC-5`, `P-AC-7`, `P-AC-10`) and [Phase 2 of the phase plan](POS_TAGGED_VRT_CORPUS_PHASE_PLAN.md). Related: [Phase 1 task plan](POS_TAGGED_VRT_CORPUS_PHASE_1_TASK_PLAN.md).

**Dependencies:** Phase 1 resource identities. Phase 2 hashes the model files named in `src/tagging.py::STANZA_MODELS`, which exist today. Phase 1's uncommitted changes touch the same module and test helpers; see Risks.

**Constraints:**

- Every run needs a document index. Folder and zip input stay supported.
- Article files are read-only. `scripts/prepare_retriever_corpus.py` is not changed.
- A rejected token skips its article, as today, and the skip is itemized.
- Tests use synthetic text and a stand-in tagger. The base install keeps working without Stanza, torch and nltk.
- Plain VRT stays the only output format in this phase. Structured VRT is Phase 3.

**Acceptance criteria**

1. `PH2-AC-7` (from `P-AC-1`) A run without a document index, with an index lacking `document_id`, `filename`, `source`, `date`, `year` or `media`, or with repeated `document_id` or `filename` values, stops before processing and says what is wrong.
2. `PH2-AC-1` (from `P-AC-1`) Selected rows equal produced VRT files plus itemized skips, with and without a limit.
3. `PH2-AC-2` (from `P-AC-10`) A missing article, empty body or rejected token is logged with its document identity, and other articles are still processed.
4. `PH2-AC-3` (from `P-AC-2`) Every token line has four non-empty fields in the order `word`, `lemma`, `pos`, `xpos`, and fallback tags are counted.
5. `PH2-AC-4` (from `P-AC-4`) The report gives the number of token span differences and names each affected document.
6. `PH2-AC-5` (from `P-AC-5`) Dehyphenation runs before tokenization and `run.log` reports detected, resolved, left-dashed and whitelist-added forms. `--no-dehyphen` passes the body unchanged.
7. `PH2-AC-6` (from `P-AC-7`) `vrt_index.csv` has one row per VRT file with document identity, counts, tagger, model identifiers and dehyphenation choice.
8. `PH2-AC-8` (from `P-AC-1`) A run that skips any row or produces no file exits with an error.

## Repository Findings

**Repository basis:** branch `climate`, commit `540dd69`, planning date 2026-12-09. Uncommitted changes (the proposal status, the phase plan and the Phase 1 task plan) were considered. Phase 1 was implemented on 2026-12-09 and is considered part of the working tree.

| Evidence | Finding | Planning implication |
|---|---|---|
| `scripts/prepare_retriever_corpus.py::main` | A folder run writes articles to `data/processed/<run>/` and `document_index.csv` to `data/logs/<run>/`. A zip run puts `document_index.csv` inside the zip as well. `document_id` is the row number before deduplication. | The folder-run index is outside the source. Add a `--document-index` option (`T1.2`). `document_id` has gaps; order by its value, not by position. |
| `data/local_press_climate_20261202.zip` index (inspected read-only) | 10,945 rows, 10,945 distinct `filename` values, `document_id` ascending from 0 to 10959. Columns include `title`, `source`, `date`, `media`, `url`, `document_name`, `filename`, `year`, `document_id`. | All six required columns exist in real builder output. |
| `src/pipeline.py::_read_index` | Reads the index only inside the source, with `dtype=str`. Returns `{}` when there is none and logs at INFO. | Replace with a loader that requires an index, checks columns, and converts `document_id` to integers (`T1.1`). A string sort would put `10` before `2`. |
| `src/pipeline.py::read_documents`, `_iter_document_files` | Reads every `.txt` file in filename order, attaches an index row when one matches, skips empty bodies with a warning, and stops at `limit` documents with a body. Files without a row are annotated. | Replace with selection by index row (`T2.2`). Unindexed files are reported and not annotated. |
| `src/pipeline.py::annotate_corpus` | Catches `ValueError` per document, logs `FAILED: <name>: <error>`, counts failures, raises when no row was written. Returns the index `DataFrame`. Writes `tagger="stanza"` and `stanza_datadir`. | Itemize skips by kind and log identity (`T2.3`). Take tagger columns from the tagger (`T4.1`). |
| `src/vrt.py::validate_token`, `to_vrt`, `write_vrt` | Raises `ValueError` for an empty field or a tab or line break. Validation runs in `to_vrt` before the file is written, so a rejected document leaves no file. | Raise a subclass so a rejected token is reported apart from other failures (`T2.1`). |
| `src/tagging.py::Tagger`, `StanzaTagger.tag_sentence` | Protocol has `folder` and `tag_sentences`. Fallbacks: `word.lemma or original.lower()`, `word.upos or "X"`, `word.xpos or word.upos or "X"`. Nothing counts them. | Add a fallback counter and an identity mapping to the tagger and the protocol (`T3.1`, `T4.1`). The three test stand-ins must gain both. |
| `src/tokenization.py::SegmenterRepository.sentences_of_tokens` | Returns tokens with spans relative to each sentence. `BetterSentenceTokenizer.span_tokenize` drops whitespace-only spans. | Check spans by comparing non-whitespace characters of the text with those of the tokens, in order (`T3.2`). |
| `src/dehyphenation.py::DehyphenationReport`, `SwedishDehyphenator._resolve` | Counts `detected`, `resolved`, `left_dashed`. Each candidate adds to `detected` and to exactly one of the other two. Whitelist additions in `_resolve` are not counted. `summary` is `"<n> dashed forms: <r> resolved, <l> left dashed"`. | Add `whitelist_added` and append it to the summary, so existing substrings still match (`T3.3`). |
| `scripts/annotate_corpus.py::main` | Builds the dehyphenator and `StanzaTagger` before any corpus read. Uses one log level for the console and `run.log`; default `WARNING` drops the INFO dehyphenation and run summary lines. Logs nothing about dehyphenation with `--no-dehyphen`. | Load the index before building the tagger (`T1.2`). Keep `run.log` at INFO or lower (`T4.3`). |
| `src/logs.py::resolve_log_level` | Maps `-v` count to `WARNING`, `INFO`, `DEBUG`, `TRACE`. | Use `resolve_log_level(max(verbose, 1))` for `run.log`. |
| Stanza 1.15.1 in the `annotate` extra; model files 8 MB, 23 MB and 150 MB | `stanza.__version__` is available. Hashing the three configured files once per run reads about 180 MB. | Record `stanza_version` and a sha256 per model file (`T4.1`). |
| `tests/annotate_corpus_test.py`, `tests/annotate_cli_test.py` | Fixtures write corpora without `document_index.csv`. Tests call `read_documents` and `annotate_corpus(source, output, tagger=...)` and assert the 12 current `vrt_index.csv` columns. | Fixtures get an index, and the tests follow the new signatures (`T1.3`, `T2.4`, `T4.5`). |
| `README.md`, section "Part-of-speech tagged VRT corpus" | Says the source is a run folder or zip, lists the index columns, and says steps are reported with `-v`. Does not mention the index requirement. | Update (`T5.1`). |
| Baselines | `make test`: 115 passed. Focused annotation tests: 66 passed. `uv run ruff check src scripts tests`: passed. `uv run mypy --strict src tests` and `uv run mypy --strict src scripts`: passed. `make typing`: fails with "Source file found twice under different module names" (known from Phase 1). | Use the split mypy commands in `V-3`. Do not fix `make typing` here. |

## Scope

**In scope**

- Requiring and checking a document index, inside the source or given by `--document-index`.
- Selecting rows in `document_id` order, matching files by `filename`, and applying `--limit` to rows.
- Itemized skips (missing, empty, rejected token, failed), unindexed files, the reconciliation line, and a non-zero exit when any row is skipped.
- Counting fallback tags, token span differences and whitelist additions.
- New `vrt_index.csv` columns and the `run.log` level.
- Tests and the README section for the annotation command.

**Out of scope**

- `<text>` and `<s>` elements, escaping, the CWB check (Phase 3).
- Run records, the copy of the fixed dehyphenation state, rerun comparison (Phase 4). Reuse of existing VRT is not planned.
- The resource check and offline loading (Phase 1).
- Changes to tokenization, tagging or dehyphenation decisions. Only counting is added.
- Changes to the corpus builder or its index.
- Fixing `make typing`.

**Affected:** `src/pipeline.py`, `src/vrt.py`, `src/tagging.py`, `src/dehyphenation.py`, `scripts/annotate_corpus.py`, `tests/annotate_corpus_test.py`, `tests/annotate_cli_test.py`, `tests/tagging_test.py`, `tests/dehyphenation_test.py`, `tests/vrt_test.py`, `README.md`. No file is created.

## Work Breakdown

### Area 1: Require a usable document index

**Objective:** A run without a usable index stops before the models are loaded and names the problem.

**Affected code:** `src/pipeline.py::_read_index` (replaced), `DOCUMENT_INDEX_NAME`, `scripts/annotate_corpus.py::main`.

**Dependencies:** None.

**Tasks:**

* [x] `T1.1` **Change:** Load and check the index.
  * **Target:** `src/pipeline.py::load_document_index` (replaces `_read_index`), new constant `REQUIRED_INDEX_COLUMNS = ("document_id", "filename", "source", "date", "year", "media")`.
  * **Current → required:** Optional index inside the source → `load_document_index(source: str | Path, document_index: str | Path | None = None) -> pd.DataFrame`, which always returns a checked index or raises.
  * **Implementation:**
    1. With `document_index` given, read that file. Otherwise read `document_index.csv` inside the folder or zip. Read with `sep=";"`, `dtype=str`, `keep_default_na=False`, `encoding="utf-8-sig"` in both cases.
    2. No index found: raise `FileNotFoundError(f"No {DOCUMENT_INDEX_NAME} in {source}; pass --document-index with the index the corpus builder wrote")`. A `document_index` path that does not exist: raise `FileNotFoundError` naming it.
    3. Missing columns: raise `ValueError(f"{path} lacks the columns: {', '.join(missing)}")`, listing them in `REQUIRED_INDEX_COLUMNS` order.
    4. Duplicate `filename` or `document_id` values: raise `ValueError` naming the column and the first few duplicates. Two rows for one file or one output name cannot both produce a VRT file.
    5. Convert `document_id` with `pd.to_numeric(..., errors="raise")` and `astype(int)`. A failure raises `ValueError` naming the column.
    6. Sort by `document_id` and reset the index.
    7. A source that is neither a folder nor a zip raises `ValueError(f"{source} is neither a folder nor a zip file")`, as today.
  * **Constraints:** `url` stays optional. Extra columns are kept and ignored.
  * **Validation:** `V-1` (`T1.3` tests), `V-4`.
* [x] `T1.2` **Change:** Add the option and load the index first.
  * **Target:** `scripts/annotate_corpus.py::main`.
  * **Current → required:** The tagger loads before the corpus is read → `--document-index` option (`document_index: str | None = None`), and `load_document_index` runs before `SwedishDehyphenator` and `StanzaTagger` are built. The frame is passed to `annotate_corpus` (`T2.3`).
  * **Implementation:** Document the option in the docstring: "The corpus builder's `document_index.csv`. Needed for a folder run, whose index is in `data/logs/<run>/`. Defaults to the index inside the source."
  * **Constraints:** The run folder and `run.log` are still created first, so the error is in `run.log`. No `.vrt` file is written.
  * **Validation:** `V-1`, `V-4`.
* [x] `T1.3` **Test:** Cover loading and stopping.
  * **Target:** `tests/annotate_corpus_test.py`, `tests/annotate_cli_test.py`.
  * **Implementation:** Add an `_write_index(folder, rows)` helper in each module that writes a semicolon-separated `utf-8-sig` CSV. Tests:
    - `test_load_document_index_reads_the_index_inside_a_folder`, `..._inside_a_zip`, `..._given_separately` (index in another `tmp_path` folder).
    - `test_load_document_index_refuses_a_source_without_an_index`: `FileNotFoundError` matching `--document-index`.
    - `test_load_document_index_names_a_missing_column`: parametrized over the six columns; `ValueError` matching the column name.
    - `test_load_document_index_refuses_duplicate_filenames`, `..._duplicate_document_ids` and `..._a_document_id_that_is_not_a_number`: `ValueError` naming the column.
    - `test_load_document_index_sorts_by_document_id_as_a_number`: ids `"10"`, `"2"`, `"1"` → order `[1, 2, 10]`.
    - `test_main_stops_before_loading_the_tagger_without_an_index` (CLI): monkeypatch `StanzaTagger` with a callable that fails the test if called; expect `FileNotFoundError`; assert no `*.vrt` under the output folder.
    - `test_main_reads_a_document_index_outside_the_source` (CLI): source folder without index, `document_index=` pointing elsewhere; one VRT is written.
  * **Validation:** `V-1`.

**Completion evidence:** `V-1` passes the tests above, and `V-4` gives the stated result.

### Area 2: Select by index and reconcile

**Objective:** Each selected row ends as one VRT file or one itemized skip, and unindexed files are listed.

**Affected code:** `src/pipeline.py::Document`, `read_documents` and `_iter_document_files` (replaced), `annotate_corpus`; `src/vrt.py::validate_token`.

**Dependencies:** Area 1.

**Tasks:**

* [x] `T2.1` **Change:** Give rejected tokens their own exception.
  * **Target:** `src/vrt.py`, NEW class `InvalidTokenError(ValueError)`; `validate_token`.
  * **Current → required:** `ValueError` → `InvalidTokenError` with the same messages.
  * **Constraints:** Subclass of `ValueError`, so existing callers and `pytest.raises(ValueError, ...)` tests still pass.
  * **Validation:** `V-1` (`tests/vrt_test.py::test_validate_token_refuses_a_field_that_would_break_the_line` expects `InvalidTokenError`).
* [x] `T2.2` **Change:** Select documents from index rows.
  * **Target:** `src/pipeline.py`: `Document` gains `document_id: int` and `filename: str`; NEW `Skip` dataclass (`document_id: int`, `filename: str`, `reason: str`); NEW `Selection` dataclass (`documents: list[Document]`, `skips: list[Skip]`, `unindexed: list[str]`, `selected: int`); NEW `select_documents(source, index: pd.DataFrame, limit: int | None = None) -> Selection`. `read_documents` and `_iter_document_files` are removed.
  * **Current → required:** Files in name order, limit on documents with a body → rows in `document_id` order, limit on rows.
  * **Implementation:**
    1. List the `.txt` names in the folder or zip once.
    2. `unindexed` = sorted names not in `index.filename`. Not affected by `limit`.
    3. Take `index.head(limit)` when `limit` is set; `selected` is its row count.
    4. For each row: no file → `Skip(..., "no article file")`. Read the file (open the zip once for the whole loop), `parse_document`, set `document_id`, `filename` and `metadata` from the row. Empty body → `Skip(..., "empty body")`. Otherwise add to `documents`.
    5. Log each skip at WARNING as `skipped document_id=<id> filename=<name>: <reason>`, and each unindexed file at WARNING as `unindexed file <name>: not in the document index`.
  * **Constraints:** Files are only read. `parse_document` keeps its signature; its new fields get defaults (`document_id=-1`, `filename=""`) so existing callers keep working.
  * **Validation:** `V-1`.
* [x] `T2.3` **Change:** Reconcile the run.
  * **Target:** `src/pipeline.py::annotate_corpus`; NEW `RunReport` dataclass.
  * **Current → required:** `annotate_corpus(source, output_folder, tagger, dehyphenator=None, limit=None) -> pd.DataFrame` → `annotate_corpus(source, output_folder, tagger, document_index: pd.DataFrame, dehyphenator=None, limit=None) -> tuple[pd.DataFrame, RunReport]`.
  * **Implementation:**
    1. `RunReport` holds `selected`, `produced`, `skips: list[Skip]`, `unindexed: list[str]`, `span_differences: list[Skip]` (`T3.2`) and a `summary()` that returns the reconciliation line.
    2. Start from `select_documents`. Per document: `InvalidTokenError` → `Skip(..., f"rejected token: {error}")`; other `ValueError` → `Skip(..., f"annotation failed: {error}")`. Log both at ERROR as `skipped document_id=<id> filename=<name>: <reason>`. Continue with the next document.
    3. After the loop, log at INFO: `Reconciliation: <selected> rows selected = <produced> VRT files + <missing> missing + <empty> empty + <rejected> rejected token + <failed> failed; <unindexed> unindexed files`.
    4. If `selected != produced + len(skips)`, raise `RuntimeError` (a code error, not a data error).
    5. Write `vrt_index.csv` only when at least one VRT was produced. With none, log the reconciliation line, then raise `ValueError(f"No document could be annotated from {source}")` as today.
  * **Constraints:** Keep the `FAILED` wording out; tests assert the new format. `scripts/annotate_corpus.py::main` unpacks the tuple and keeps its `Run summary:` line.
  * **Validation:** `V-1`.
* [x] `T2.4` **Test:** Reconcile a mixed corpus.
  * **Target:** `tests/annotate_corpus_test.py`.
  * **Implementation:**
    - Replace the `corpus_folder` fixture with one that also writes `document_index.csv` for `one.txt` and `two.txt`. Rewrite the `read_documents` tests against `select_documents`, and pass `document_index=annotate.load_document_index(corpus_folder)` in every `annotate_corpus` call.
    - Extend `FakeTagger` with `reject_on: str | None` that returns a token whose lemma holds a tab.
    - NEW fixture `mixed_corpus`: rows `document_id` 1–5 for `ok_a.txt`, `missing.txt` (no file), `empty.txt` (title only), `broken.txt` (contains `fail_on`), `rejected.txt` (contains `reject_on`), plus row 6 `ok_b.txt`, and a file `extra.txt` with no row.
    - `test_annotate_corpus_reconciles_every_selected_row`: produced VRT names are `ok_a.vrt` and `ok_b.vrt`; `report.selected == 6`; `report.produced + len(report.skips) == report.selected`; skip reasons by `document_id` are 2 → `no article file`, 3 → `empty body`, 4 → starts with `annotation failed`, 5 → starts with `rejected token`; `report.unindexed == ["extra.txt"]`; `caplog` holds `skipped document_id=5 filename=rejected.txt` and the `Reconciliation:` line.
    - `test_limit_applies_to_selected_rows`: `limit=3` gives `selected == 3`, `produced == 1`, two skips, and `unindexed` still `["extra.txt"]`.
    - `test_annotate_corpus_follows_document_id_order`: rows `b.txt` id 1 and `a.txt` id 2 → `list(frame.document_name) == ["b", "a"]`.
    - Update `test_annotate_corpus_keeps_going_when_one_document_fails` and `test_annotate_corpus_raises_when_every_document_fails` to the new log text.
  * **Validation:** `V-1`.

**Completion evidence:** `V-1` passes, and `V-5` shows the reconciliation line in a real run.

### Area 3: Count fallbacks, span differences and whitelist additions

**Objective:** The counts the report needs exist and are tested on their own.

**Affected code:** `src/tagging.py::Tagger`, `StanzaTagger`; `src/pipeline.py::AnnotationPipeline`; `src/dehyphenation.py::DehyphenationReport`, `SwedishDehyphenator._resolve`.

**Dependencies:** None. Can run in parallel with Areas 1 and 2.

**Tasks:**

* [x] `T3.1` **Change:** Count fallback tags.
  * **Target:** `src/tagging.py::StanzaTagger.__init__`, `tag_sentence`; `Tagger` protocol.
  * **Current → required:** Fallbacks are silent → `self.fallbacks: collections.Counter[str]` with keys `lemma`, `pos`, `xpos`, one count per token field that was substituted. `xpos` counts when `word.xpos` is empty, whether the value came from `upos` or `X`.
  * **Implementation:** Add `fallbacks: Counter[str]` to the `Tagger` protocol. Counts cover every tagged sentence, including those of documents later skipped.
  * **Constraints:** The token values do not change.
  * **Validation:** `V-1`: extend `tests/tagging_test.py::test_tag_sentence_falls_back_when_stanza_gives_no_lemma_or_tag` to assert `tagger.fallbacks == Counter(lemma=1, pos=1, xpos=1)`, and assert an empty counter in `test_tag_sentence_maps_the_stanza_words_to_tokens`.
* [x] `T3.2` **Change:** Check token spans per document.
  * **Target:** `src/pipeline.py`, NEW `tokens_match_text(text: str, sentences: list[list[Span]]) -> bool`; `AnnotationPipeline.annotate`.
  * **Current → required:** No check → `annotate` compares `re.sub(r"\s", "", text)` with the joined token texts, each also stripped of whitespace, for the text passed to `SegmenterRepository.sentences_of_tokens`. A mismatch adds a `Skip`-shaped record (identity, reason `token span difference`) to `AnnotationPipeline.span_differences` and logs it at WARNING. The document is still written.
  * **Implementation:** `annotate_corpus` copies `pipeline.span_differences` into `RunReport.span_differences` and logs at INFO `Token span differences: <n>`, followed by `: <name>, <name>` when `n > 0`.
  * **Constraints:** Tokenization does not change. `Span` is imported from `tokenization`.
  * **Validation:** `V-1`: in `tests/annotate_corpus_test.py`, `test_tokens_match_text_ignores_whitespace_and_punctuation_splits` (text `"Hej, du.\n\nJa."` with its real tokens → True) and `test_tokens_match_text_finds_a_dropped_character` (one token removed → False); `test_annotate_corpus_names_a_document_with_a_span_difference` monkeypatches `pipeline.SegmenterRepository.sentences_of_tokens` to drop the last token of `two.txt` and asserts `report.span_differences` names `two` and `caplog` holds `Token span differences: 1`.
* [x] `T3.3` **Change:** Count whitelist additions.
  * **Target:** `src/dehyphenation.py::DehyphenationReport` (`whitelist_added: int = 0`, `summary`), `SwedishDehyphenator._resolve`.
  * **Current → required:** Not counted → incremented where `_resolve` adds `selected_key` to the whitelist. `summary` becomes `"<n> dashed forms: <r> resolved, <l> left dashed, <w> added to the whitelist"`.
  * **Constraints:** `add_to_whitelist` (a manual review call) does not count. No decision changes.
  * **Validation:** `V-1`: update `tests/dehyphenation_test.py::test_report_says_what_the_counts_mean` to the new string; NEW `test_report_counts_whitelist_additions_once` (the same joined form twice gives `whitelist_added == 1`, `resolved == 2`); NEW `test_detected_equals_resolved_plus_left_dashed` on a text with a joined, a dashed-by-frequency, an obvious-compound and an undecided form.

**Completion evidence:** `V-1` passes the tests above.

### Area 4: Extend `vrt_index.csv` and report at default verbosity

**Objective:** The index identifies the tagger, models and dehyphenation choice, and `run.log` holds the report without `-v`.

**Affected code:** `src/tagging.py::Tagger`, `StanzaTagger.__init__`; `src/pipeline.py::annotate_corpus`; `scripts/annotate_corpus.py::main`.

**Dependencies:** Areas 2 and 3.

**Tasks:**

* [x] `T4.1` **Change:** Give the tagger an identity.
  * **Target:** `src/tagging.py::StanzaTagger.__init__`; `Tagger` protocol gains `identity: dict[str, str]`.
  * **Current → required:** The pipeline writes `tagger="stanza"` and `stanza_datadir` → `identity` holds, in order: `tagger` (`"stanza"`), `stanza_datadir`, `stanza_version` (`stanza.__version__`), and for each key in `STANZA_MODELS["sv"]` (`lem_model` as `lemma_model`, `pos_model`, `pretrain_pos_model`) the relative path and a `<name>_sha256` column.
  * **Implementation:** NEW helper `file_sha256(path: str) -> str` reading in 1 MiB blocks. Compute once in `__init__`, after Stanza is imported.
  * **Constraints:** `folder` stays on the protocol. The tagging test fake (`fixture_fake_stanza`) gains `__version__="0.0-test"`; do not fall back silently when the attribute is missing.
  * **Validation:** `V-1`: NEW `tests/tagging_test.py::test_identity_names_the_models_and_their_hashes` (empty model files → each hash is `e3b0c442...b855`, `stanza_version == "0.0-test"`).
* [x] `T4.2` **Change:** Write the new columns.
  * **Target:** `src/pipeline.py::annotate_corpus`; `AnnotationPipeline` records whether a dehyphenator is set.
  * **Current → required:** Columns `document_name … stanza_datadir` → `document_id`, `document_name`, `filename`, `title`, `source`, `date`, `year`, `media`, `url`, `vrt_file`, `num_sentences`, `num_tokens`, then `tagger.identity` in its order, then `dehyphen` (`True` or `False`).
  * **Constraints:** One row per produced VRT file only. Metadata comes from the index row.
  * **Validation:** `V-1`, `V-5`.
* [x] `T4.3` **Change:** Keep the report in `run.log` at default verbosity.
  * **Target:** `scripts/annotate_corpus.py::main`.
  * **Current → required:** `run.log` uses the console level → `run.log` uses `resolve_log_level(max(verbose, 1))`; the console keeps `resolve_log_level(verbose)`. After the run, log at INFO `Fallback tags: <l> lemma, <p> pos, <x> xpos` from `tagger.fallbacks`, and `dehyphen: <report>` or `dehyphen: off`.
  * **Constraints:** The corpus builder's logging does not change.
  * **Validation:** `V-1`, `V-5`.
* [x] `T4.4` **Change:** Exit with an error when a row was skipped.
  * **Target:** `scripts/annotate_corpus.py::main`.
  * **Current → required:** The command exits 0 when at least one VRT was written → after the report lines, `raise typer.Exit(code=1)` when `report.skips` is not empty. A run that produces no file already raises (`T2.3`). Both write the reconciliation line first, so the cause is in `run.log`.
  * **Constraints:** Files and `vrt_index.csv` are written before the exit. Unindexed files and span differences do not change the exit code.
  * **Validation:** `V-1`, `V-5`.
* [x] `T4.5` **Test:** Check columns and the default-verbosity log.
  * **Target:** `tests/annotate_corpus_test.py`, `tests/annotate_cli_test.py`.
  * **Implementation:**
    - Both `FakeTagger` classes gain `fallbacks = Counter()` and an `identity` dict with the keys of `T4.1`.
    - Update the column assertion in `test_annotate_corpus_writes_one_vrt_and_one_index_row_per_document` to the `T4.2` list, and assert `document_id` values.
    - NEW `test_every_token_line_has_four_non_empty_fields`: every line of every written VRT splits into four non-empty fields.
    - NEW CLI `test_main_exits_with_an_error_when_a_row_is_skipped`: a corpus with one missing article → `typer.Exit` with code 1, one VRT and the index written, `Reconciliation:` in `run.log`; a fully produced corpus exits normally.
    - NEW CLI `test_main_reports_at_default_verbosity`: `verbose=0`; `run.log` holds `Reconciliation:`, `Fallback tags:`, `Token span differences:` and `added to the whitelist`.
    - Extend `test_main_dehyphenates_by_default_and_can_be_turned_off`: `vrt_index.csv` `dehyphen` is `True` and `False`, and the second `run.log` holds `dehyphen: off`. The existing VRT assertions show that `--no-dehyphen` passes the body unchanged and that dehyphenation precedes tokenization.
  * **Validation:** `V-1`.

**Completion evidence:** `V-1` passes, and `V-5` shows the columns and log lines in a real run.

### Area 5: Update the README

**Objective:** The README describes the index requirement, selection, the report and the new columns.

**Affected code:** `README.md`, section "Part-of-speech tagged VRT corpus"; module docstrings of `src/pipeline.py` and `scripts/annotate_corpus.py`.

**Dependencies:** Areas 1 to 4.

**Tasks:**

* [x] `T5.1` **Change:** Describe the Phase 2 behavior.
  * **Target:** `README.md`; `src/pipeline.py` module docstring ("metadata is read from the `document_index.csv` … when it is there"); `scripts/annotate_corpus.py` module docstring.
  * **Current → required:** No index requirement → the example command for a folder run passes `--document-index data/logs/<run timestamp>/document_index.csv`; text states the six required columns, `document_id` order, that `--limit` counts index rows, that unindexed files are listed and not annotated, the skip kinds, the `vrt_index.csv` columns, and that `run.log` keeps the report without `-v`.
  * **Constraints:** Follow `.github/instructions/readme.instructions.md`. Describe plain VRT only; Phase 3 behavior is not described.
  * **Validation:** `V-6`.

**Completion evidence:** `V-6` passes.

## Acceptance-Criteria Coverage

| Criterion | Task IDs | Validation IDs | Expected evidence |
|---|---|---|---|
| `PH2-AC-7` | `T1.1`, `T1.2`, `T1.3` | `V-1`, `V-4` | Each missing column, a missing index, and repeated `document_id` or `filename` values stop the run with a named cause, before the tagger is built and with no VRT file. |
| `PH2-AC-1` | `T2.2`, `T2.3`, `T2.4` | `V-1`, `V-5` | `selected == produced + skips` with and without `limit`, and the reconciliation line in `run.log`. |
| `PH2-AC-2` | `T2.1`, `T2.2`, `T2.3`, `T2.4` | `V-1` | Missing, empty and rejected documents are logged with `document_id` and `filename`, and the other documents are written. |
| `PH2-AC-3` | `T2.1`, `T3.1`, `T4.3`, `T4.5` | `V-1`, `V-5` | Every token line has four non-empty fields, and `Fallback tags:` counts appear in `run.log`. |
| `PH2-AC-4` | `T3.2`, `T4.3` | `V-1`, `V-5` | `Token span differences: <n>` with the document names. |
| `PH2-AC-5` | `T3.3`, `T4.3`, `T4.5` | `V-1`, `V-5` | `run.log` holds the four counts at default verbosity, detected equals resolved plus left dashed, and `--no-dehyphen` keeps the body. |
| `PH2-AC-6` | `T4.1`, `T4.2`, `T4.5` | `V-1`, `V-5` | `vrt_index.csv` has the `T4.2` columns, one row per VRT file. |
| `PH2-AC-8` | `T4.4`, `T4.5` | `V-1`, `V-5` | A run with a skipped row exits 1 with the reconciliation line in `run.log`; a complete run exits 0. |

## Validation And Testing

| ID | Check and target | Command or method | Covers | Expected result | Baseline |
|---|---|---|---|---|---|
| `V-1` | Focused tests | `uv run pytest tests/annotate_corpus_test.py tests/annotate_cli_test.py tests/tagging_test.py tests/dehyphenation_test.py tests/vrt_test.py` | `PH2-AC-1` to `PH2-AC-8` | New and updated tests pass | Pass (66 passed, current tests only) |
| `V-2` | Full suite | `make test` | Existing behavior | No regressions | Pass (115 passed) |
| `V-3` | Typing and lint | `uv run mypy --strict src tests`, `uv run mypy --strict src scripts`, `uv run ruff check src scripts tests` | All | No issues | Pass. `make typing` fails before this phase |
| `V-4` | Stop without an index | Make a scratch folder with one `.txt` file and no index; run `uv run python scripts/annotate_corpus.py <scratch folder> --output-folder <scratch>/vrt --stanza-datadir <scratch>/no-models`. Repeat with `--document-index` pointing to a CSV that lacks `media` | `PH2-AC-7` | Non-zero exit; the first error names `--document-index`, the second names `media`; neither mentions the model folder; no `.vrt` file | Not run: depends on `T1.2`. Today the run fails on the model folder first |
| `V-5` | Real run, small limit | `STANZA_DATADIR=$PWD/models uv run --extra annotate python scripts/annotate_corpus.py data/local_press_climate_20261202.zip --output-folder <scratch>/vrt --dehyphen-folder <scratch>/dehyphen --word-frequencies models/word-frequencies.pkl --limit 20`, then read `run.log` and `vrt_index.csv` | `PH2-AC-1`, `PH2-AC-3` to `PH2-AC-6` | `Reconciliation: 20 rows selected = …` adds up; `Fallback tags:`, `Token span differences:` and the `dehyphen:` line are present without `-v`; `vrt_index.csv` has the `T4.2` columns and hashes that match `sha256sum` of the model files | Not run: depends on Areas 1 to 4 |
| `V-6` | README and docstrings | Read `README.md` and the two module docstrings for `--document-index`, required columns, selection, limit, skip kinds, columns and default `run.log` content | `PH2-AC-1`, `PH2-AC-6`, `PH2-AC-7` | All present and matching the code | Fail today (none described) |
| `V-7` | No dependency change | `git diff --stat -- pyproject.toml uv.lock` | Base install | No output | Pass |

`V-5` reads real article text locally only. Write its output to the scratch folder, not to `data/`, and do not commit it.

## Deliverables

| Deliverable | Target | Task IDs | Completion evidence |
|---|---|---|---|
| Index loader | `src/pipeline.py::load_document_index` | `T1.1` | `V-1`, `V-4` |
| `--document-index`, early load and exit code | `scripts/annotate_corpus.py::main` | `T1.2`, `T4.3`, `T4.4` | `V-1`, `V-4`, `V-5` |
| Rejected-token exception | `src/vrt.py::InvalidTokenError`, `validate_token` | `T2.1` | `V-1` |
| Selection and reconciliation | `src/pipeline.py::select_documents`, `Skip`, `Selection`, `RunReport`, `annotate_corpus`, `Document` | `T2.2`, `T2.3` | `V-1`, `V-5` |
| Span check | `src/pipeline.py::tokens_match_text`, `AnnotationPipeline.annotate` | `T3.2` | `V-1` |
| Fallback counter and identity | `src/tagging.py::Tagger`, `StanzaTagger`, `file_sha256` | `T3.1`, `T4.1` | `V-1`, `V-5` |
| Whitelist-addition count | `src/dehyphenation.py::DehyphenationReport`, `SwedishDehyphenator._resolve` | `T3.3` | `V-1` |
| `vrt_index.csv` columns | `src/pipeline.py::annotate_corpus` | `T4.2` | `V-1`, `V-5` |
| Tests | `tests/annotate_corpus_test.py`, `tests/annotate_cli_test.py`, `tests/tagging_test.py`, `tests/dehyphenation_test.py`, `tests/vrt_test.py` | `T1.3`, `T2.4`, `T3.1`–`T3.3`, `T4.1`, `T4.5` | `V-1`, `V-2` |
| Documentation | `README.md`, module docstrings | `T5.1` | `V-6` |

## Implementation Evidence

Run on 2026-12-09, branch `pos-tagged-vrt-corpus`, on top of the committed Phase 1.

| ID | Command or method | Result |
|---|---|---|
| `V-1` | `uv run pytest tests/annotate_corpus_test.py tests/annotate_cli_test.py tests/tagging_test.py tests/dehyphenation_test.py tests/vrt_test.py` | Pass: 101 passed |
| `V-2` | `make test` | Pass: 151 passed, 2 skipped |
| `V-3` | `uv run mypy --strict src tests`, `uv run mypy --strict src scripts`, `uv run ruff check src scripts tests`, `uv run ruff format --check src scripts tests` | Pass. `make typing` was not run; it failed before this phase (duplicate module names) |
| `V-4` | Scratch folder with one `.txt` and no index, then `--document-index` pointing to a CSV without `media` | Pass: first error names `--document-index`, second names `media`; neither mentions the model folder; no `.vrt` file |
| `V-5` | Real run on `data/local_press_climate_20261202.zip`, `--limit 20`, output in the scratchpad | Pass: `Reconciliation: 20 rows selected = 20 VRT files + 0 missing + 0 empty + 0 rejected token + 0 failed; 0 unindexed files`; `Fallback tags: 0 lemma, 0 pos, 0 xpos`; `Token span differences: 0`; `dehyphen: 11 dashed forms: 9 resolved, 2 left dashed, 8 added to the whitelist`; `vrt_index.csv` has 20 rows with the `T4.2` columns and the three model hashes equal `sha256sum` output; exit 0 |
| `V-6` | Read `README.md` and both module docstrings | Pass: `--document-index`, required columns, `document_id` order, `--limit` on rows, skip kinds, exit code, `vrt_index.csv` columns and the default `run.log` lines are described |
| `V-7` | `git diff --stat -- pyproject.toml uv.lock` | Pass: no output |

Criteria with supporting evidence: `PH2-AC-1` to `PH2-AC-8`. The V-5 run had no skipped row, so the non-zero exit (`PH2-AC-8`), skip itemization (`PH2-AC-2`) and non-zero span differences (`PH2-AC-4`) are shown by the fixture tests (`test_annotate_corpus_reconciles_every_selected_row`, `test_main_exits_with_an_error_when_a_row_is_skipped`, `test_annotate_corpus_names_a_document_with_a_span_difference`), not by the real run.

**Deviations**

- `scripts/annotate_corpus.py::main` logs the index error before re-raising, so the cause is in `run.log` as `T1.2` requires. Without it the exception reached only the console.
- `load_document_index` checks repeated `document_id` values after converting to integers, so `"01"` and `"1"` count as the same id. Repeated `filename` values are checked first. A helper, `_read_index_source`, keeps the function under the complexity limit.
- `main` flushes the dehyphenator in a `finally`, so the whitelist is saved when the run later stops with an error.
- `tests/annotate_corpus_test.py` and `tests/dehyphenation_test.py` start with a file-level `# ruff: noqa: PLR2004`, because they compare with counts of small synthetic corpora.

## Progress Tracker

| Area | Status | Dependencies | Notes |
|---|---|---|---|
| Area 1: Require a usable document index | Done | None | `V-1`, `V-4` pass |
| Area 2: Select by index and reconcile | Done | Area 1 | `V-1`, `V-5` pass |
| Area 3: Count fallbacks, span differences and whitelist additions | Done | None | `V-1` passes |
| Area 4: Extend `vrt_index.csv` and report at default verbosity | Done | Areas 2, 3 | `V-1`, `V-5` pass; built on the committed Phase 1 `StanzaTagger` |
| Area 5: Update the README | Done | Areas 1 to 4 | `V-6` passes |

## Definition Of Done

- [x] Every acceptance criterion has the evidence listed in the coverage table.
- [x] All work areas and deliverables are complete.
- [x] `V-1` to `V-3` and `V-5` to `V-7` pass, and `V-4` gives the stated errors.
- [x] Preserved behavior is regression-tested: folder and zip input, plain VRT output (`test_output_is_plain_verticalized_text`), `--no-dehyphen`, whitelist persistence (`test_main_keeps_the_whitelist_between_runs`), and unchanged token values.
- [x] `README.md` and the module docstrings match the code.
- [x] This tracker and the phase plan's Phase 2 status are updated, and deviations are recorded.
- [x] No unresolved question affects implementation, correctness or validation.

## Risks And Open Questions

- **Overlap with Phase 1.** Phase 1 is implemented but uncommitted. It changes `src/tagging.py` (it adds `STANZA_MANIFEST` and `STANZA_PRETRAIN_VECTORS`) and the `_model_folder` helpers in `tests/tagging_test.py` and `tests/annotate_cli_test.py`. Commit Phase 1 first, or implement Area 4 on top of the working tree, so `T4.1` edits the current `StanzaTagger.__init__`. `T4.1` still hashes only the three model files in `STANZA_MODELS`; the manifest and word-vector identity are recorded by Phase 1 and the run record in Phase 4.
- **Source without a zip index.** A zip from an older builder run without `document_index.csv` now stops. Pass the matching `data/logs/<run>/document_index.csv` with `--document-index`. This follows the proposal decision that every run needs an index.
- **Exit code.** A run that skips rows now exits 1 even though it writes the other files. Callers that treat any exit 0 as success must read `run.log`. This is intended: a partial corpus is not a complete one.
- **Changed return type.** `annotate_corpus` returns a tuple, and `read_documents` is removed. The only callers are `scripts/annotate_corpus.py::main` and the tests (verified with `grep`).
- **Fallback counts include skipped documents.** The tagger counts every sentence it tags. If a document is later rejected, its fallbacks stay in the count. The report states totals per run, not per written file.
- **Stop rule.** If the verified repository state differs from this plan, stop and report the evidence. Do not design a replacement or broaden scope.
