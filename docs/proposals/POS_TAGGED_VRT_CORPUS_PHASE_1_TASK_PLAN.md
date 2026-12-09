# Phase 1 Task Plan: Resource Validation And Upstream Comparison

## Phase Summary

**Goal:** Show that the configured resources load together and that tagging matches `pyriksprot_tagger`, or record where it does not.

**Readiness:** Validated.

**Sources:** [Proposal](POS_TAGGED_VRT_CORPUS.md) (`P-AC-9`, `P-AC-11`, `P-AC-12`) and [Phase 1 of the phase plan](POS_TAGGED_VRT_CORPUS_PHASE_PLAN.md).

**Dependencies:** The files in `models/` (present) and a runnable `pyriksprot_tagger` environment (verified, see findings).

**Constraints:**

- Stanza and the existing migrated components are fixed. `pyriksprot` is not a runtime dependency.
- The sibling repositories are read-only. Their code is run only to produce reference output.
- Models and the frequency list are never tracked or packaged.
- Compare both tools from the same starting state. An empty dehyphenation state is used until the parliamentary state is available.

**Acceptance criteria**

1. `PH1-AC-1` (from `P-AC-12`) A run stops before processing when a required model, pretraining file or manifest is missing.
2. `PH1-AC-2` (from `P-AC-12`) Provenance and identity are recorded for the models, manifest and frequency list, and no model or frequency file is tracked or packaged.
3. `PH1-AC-3` (from `P-AC-11`) Comparisons on representative synthetic text show parity or document each difference, including per-sentence Stanza calls and fallback tags.
4. `PH1-AC-4` (from `P-AC-9`) A base `uv sync` installs neither torch nor Stanza, and `README.md` documents the annotation extra and required resources.

## Repository Findings

**Repository basis:** branch `climate`, commit `540dd69`, planning date 2026-12-09. Uncommitted changes (the proposal status and the phase plan) were considered. No code is changed yet.

| Evidence | Finding | Planning implication |
|---|---|---|
| `src/tagging.py::resolve_stanza_datadir` | Checks only `lem/sv_suc_lemmatizer.pt` and `pos/full_sv_talbanken_tagger.pt`. | Extend the check (`T1.1`). |
| Probe on a scratch copy of `models/`, Stanza 1.15.1, downloads disabled | Loading fails without `sv/pretrain/conll17.pt` (`FileNotFoundError`) and without `resources.json` (`ResourcesFileNotFoundError`). It still loads without `pos/full_sv_talbanken.pretrain.pt`. | Required set is the lemma model, POS model, `resources.json` and `conll17.pt`. The pretraining file stays in the check because the tagger configures it and the upstream layout has it. |
| Same probe through `StanzaTagger` as it is today, with `STANZA_RESOURCES_URL` pointing to a closed port | Fails requesting `resources_1.15.0.json`, even with every file present. `stanza.Pipeline` is built without `download_method`. | A run can contact the Stanza server, so the resource set is not fixed by the local folder. Pass `download_method=None` (`T1.2`). With it, the probe loads and tags. |
| `src/tagging.py::StanzaTagger.tag_sentence` | Copies `word.upos` to `pos`. On the sample sentence the model gives `PN`, `VB`, `DT`, `NN`, `MAD` and xpos such as `PN.NEU.SIN.DEF.SUB+OBJ`. | These are SUC-style tags, not Universal POS. `src/vrt.py::Token` calls `pos` a "Universal part-of-speech tag" (`T3.5`). |
| `pyriksprot_tagger/taggers/stanza_tagger.py::StanzaTagger._to_dict` | Writes `w.upos` and `w.xpos` unchanged, with no fallback. Lemma falls back to `w.text.lower()`, as in Retriever. | Retriever's `X` and xpos-from-pos fallbacks are an intentional difference (`T3.4`). |
| `StanzaTaggerFactory.create` | Does not pass `tokenize_no_ssplit`, so `StanzaTagger` keeps its default `True`. The Sparv tokenizer then returns the whole text as one sentence, and Stanza tags it as one sentence. | Retriever tags each sentence separately. This difference is expected to change some tags. It is isolated in `T3.3`. |
| `StanzaTagger(tokenize_no_ssplit=False)` upstream | Adds `--SENTENCE--` rows with tag `MAD` between sentences. | This mode is the only upstream source of sentence boundaries. The export script must map those rows to a sentence index (`T3.1`). |
| `pyriksprot_tagger/.venv` | Python 3.13, Stanza 1.10.1. A probe with `/data/sparv/models/stanza` loaded and tagged. Commits: `pyriksprot_tagger` `5e5668d`, `pyriksprot` `006ad1a` (working tree has uncommitted `.python-version` and `pyriksprot/sql/version` changes). | Library versions differ from Retriever's Python 3.15 and Stanza 1.15.1. Record both and separate library effects from per-sentence effects (`T3.3`). |
| `pyriksprot/dehyphenation/swe_dehyphen.py` | The upstream dehyphenator is the earlier implementation, not the paper-based replacement in `src/dehyphenation.py`. | Differences in dehyphenation are expected. Record them; do not copy upstream code (`T3.4`). |
| `models/*`, `/data/sparv/models/stanza`, `swedeb/sample-data/data/1867-2020/v1.4.1/dehyphen/word-frequencies.pkl` | All five Stanza files and `resources.json` in `models/` are byte-identical to `/data/sparv/models/stanza`. `models/word-frequencies.pkl` (sha256 `daeb099e...fec9`) is byte-identical to the `swedeb` copy. The list loads in `SwedishDehyphenator` with 1,992,497 forms. | Provenance for `T2.1`. |
| `git ls-files`, `.gitignore` | No `.pt`, `.pkl` or `resources.json` file is tracked. `models/` and `data/` are ignored. | `PH1-AC-2` holds today and is checked again after the changes (`V-9`). |
| `scripts/prepare_retriever_corpus.py::save_archive` | The zip option writes only articles and `document_index.csv`. | Nothing in the corpus builder can package a model. |
| `uv.lock`, `uv sync --dry-run` into a fresh environment | torch, Stanza and nltk are locked only under `extra == 'annotate'`. A base sync would install 30 packages, none of them torch, Stanza or nltk. | The base-install half of `PH1-AC-4` holds today. The README half does not (`T4.1`). |
| `README.md` | Gives `--stanza-datadir /data/sparv/models/stanza`. Does not list the required files, the offline behavior, or the tag sets. | Update (`T4.1`). |
| Baselines | `make test`: 115 passed. `uv run ruff check src scripts tests`: passed. `uv run mypy --strict src tests` and `uv run mypy --strict src scripts`: passed. `make typing`: fails with "Source file found twice under different module names: scripts.annotate_corpus and annotate_corpus". | The `make typing` failure is not caused by this phase and is not fixed here. Use the two split commands in `V-3`. |

## Scope

**In scope**

- The resource check and offline loading in `src/tagging.py`, with tests.
- A written record of resource identity and provenance.
- A reproducible comparison with `pyriksprot_tagger`, a regression test for it, and a record of the differences.
- Correcting how `pos` and `xpos` are described.
- README setup instructions.

**Out of scope**

- Indexed runs, run reports, fallback-tag counting and `vrt_index.csv` fields (Phase 2).
- Structured VRT and the CWB check (Phase 3).
- Run records, the copy of the fixed dehyphenation state and rerun comparison (Phase 4).
- Whether the parliamentary frequency list and state suit newspaper text, and a gate for a missing frequency list (Phase 5). A missing frequency file still only logs a warning.
- Fixing the `make typing` failure.
- Changing tokenization or tagging behavior. A difference that calls for it is reported (see Risks).

**Affected:** `src/tagging.py`, `src/vrt.py` (docstring), `tests/`, `scripts/dev/`, `docs/`, `README.md`.

## Work Breakdown

### Area 1: Stop on missing resources and load offline

**Objective:** A run with an incomplete model folder fails before any document is processed, and loading never contacts the Stanza server.

**Affected code:** `src/tagging.py::resolve_stanza_datadir`, `src/tagging.py::StanzaTagger.__init__`, `tests/tagging_test.py`, `tests/annotate_cli_test.py`.

**Dependencies:** None.

**Tasks:**

* [x] `T1.1` **Change:** Require the full Stanza file set.
  * **Target:** `src/tagging.py::resolve_stanza_datadir` and `STANZA_MODELS`.
  * **Current → required:** Two files are checked → the lemma model, POS model, pretraining POS model, `resources.json` and `sv/pretrain/conll17.pt` are all checked, in that order.
  * **Implementation:** Add the manifest and `conll17.pt` paths as named constants beside `STANZA_MODELS`. Keep the existing `FileNotFoundError` wording, listing every missing path relative to the folder.
  * **Constraints:** The folder is still checked before Stanza is imported, so the error shows without the annotate extra. `STANZA_DATADIR` fallback is unchanged.
  * **Validation:** `V-1`, `V-6`.
* [x] `T1.2` **Change:** Load Stanza models without downloading.
  * **Target:** `src/tagging.py::StanzaTagger.__init__`, options passed to `stanza.Pipeline`.
  * **Current → required:** No `download_method` → `download_method=None`.
  * **Implementation:** Add the option to the `options` dict. Add a comment that the run must use only the local folder.
  * **Constraints:** No other Stanza option changes.
  * **Validation:** `V-1`, `V-7`.
* [x] `T1.3` **Test:** Cover the new check and option.
  * **Target:** `tests/tagging_test.py`, `tests/annotate_cli_test.py`.
  * **Current → required:** Both `_model_folder` helpers create three files → they create all five.
  * **Implementation:**
    - In `tests/tagging_test.py`, add a parametrized test that removes each of the five files in turn and expects `FileNotFoundError` naming that file, raised before the `fake_stanza` pipeline is built.
    - Extend `test_the_pipeline_gets_the_model_paths_and_pretokenized_input` to assert `options["download_method"] is None`.
    - In `tests/annotate_cli_test.py`, add a test that calls `annotate_corpus.main` with the real `StanzaTagger` and a folder lacking `sv/pretrain/conll17.pt`. It expects `FileNotFoundError`, and `list(output.glob("*/*.vrt")) == []`.
  * **Constraints:** Use `tmp_path` and `monkeypatch` only. The existing `match="is missing: lem/sv_suc_lemmatizer.pt"` test must still pass unchanged.
  * **Validation:** `V-1`.

**Completion evidence:** `V-1` passes, and `V-6` and `V-7` give the stated results.

### Area 2: Record resource identity and provenance

**Objective:** The resources of a run can be identified from the repository, and none is tracked.

**Affected code:** `docs/annotation_resources.md` (`NEW`).

**Dependencies:** None. Area 3 adds its results to the same file.

**Tasks:**

* [x] `T2.1` **Change:** Write the resource record.
  * **Target:** `docs/annotation_resources.md` (`NEW`).
  * **Current → required:** No record → a table of every required file with its role, size and sha256 (from `sha256sum` on `models/`), plus provenance.
  * **Implementation:**
    - Files: the five Stanza files, `resources.json` and `models/word-frequencies.pkl`.
    - Provenance: the Stanza files are copies of `/data/sparv/models/stanza` (verified byte-identical with `cmp`); the frequency list is identical to the `swedeb` copy named in the findings and holds 1,992,497 forms.
    - Library versions: Retriever Python 3.15, Stanza 1.15.1, torch 2.15.0 (read from `uv run python`); upstream Python 3.13 and Stanza 1.10.1, with the two commits.
    - Statement that the models and list are local resources and are not redistributed.
  * **Constraints:** Write in the style of `.claude/rules/writing-style.md`. Do not include corpus text.
  * **Validation:** `V-8`.
* [x] `T2.2` **Test:** Confirm nothing is tracked or packaged.
  * **Target:** none (check only).
  * **Current → required:** → `git ls-files` lists no `.pt`, `.pkl` or `resources.json` file, and `models/` and `data/` are ignored, after all changes.
  * **Validation:** `V-9`.

**Completion evidence:** `V-8` and `V-9` pass.

### Area 3: Compare with `pyriksprot_tagger`

**Objective:** Tokens, sentence boundaries, lemmas, POS, XPOS and dehyphenation are compared with `pyriksprot_tagger`, with every difference explained.

**Affected code:** `scripts/dev/export_upstream_tags.py` (`NEW`), `tests/fixtures/parity_sample.txt` (`NEW`), `tests/fixtures/parity_dehyphen_sample.txt` (`NEW`), `tests/fixtures/parity_upstream_single.tsv` (`NEW`), `tests/fixtures/parity_upstream_sentences.tsv` (`NEW`), `tests/tagging_parity_test.py` (`NEW`), `src/vrt.py::Token`, `docs/annotation_resources.md`.

**Dependencies:** Area 1 (the real-model tests construct `StanzaTagger`). Area 2 (the record file).

**Tasks:**

* [x] `T3.1` **Change:** Add a script that exports upstream output.
  * **Target:** `scripts/dev/export_upstream_tags.py` (`NEW`).
  * **Current → required:** No way to reproduce upstream output → an `argparse` script (the upstream environment is not known to have Typer), run with the `pyriksprot_tagger` environment's Python, that writes upstream results for a text file.
  * **Implementation:**
    - Import upstream modules with `importlib.import_module` inside the functions, so `make typing` does not need them.
    - `--mode single`: build `StanzaTaggerFactory.factory(...)` with `stanza_datadir`, `preprocessors="dedent,strip"`, `use_gpu=False`, then `create()`. This is the production path. Write one `token<TAB>lemma<TAB>pos<TAB>xpos` line per token.
    - `--mode sentences`: build `StanzaTagger(..., tokenize_no_ssplit=False, preprocessors="dedent,strip", use_gpu=False)`. Replace each `--SENTENCE--` row with an empty line, so sentence boundaries are blank lines.
    - `--mode dehyphen`: build upstream `SwedishDehyphenator(data_folder=<empty folder>, word_frequencies=<pkl path>)` and write `dehyphen_text` output.
    - Write only to the path given. Never write inside the sibling repositories.
  * **Constraints:** Typed for `mypy --strict`, Ruff-clean, 140 columns. The script holds no upstream code.
  * **Validation:** `V-3`, `V-5`, `V-11`.
* [x] `T3.2` **Change:** Add synthetic samples and upstream reference files.
  * **Target:** the four `tests/fixtures/` files listed above (`NEW`).
  * **Current → required:** No fixtures → written samples and the upstream output for them.
  * **Implementation:**
    - `parity_sample.txt`: original Swedish text of several paragraphs with at least six sentences, no line-break hyphens, and cases for abbreviations, numbers with decimals, quotes, parentheses and a sentence ending in a quotation.
    - `parity_dehyphen_sample.txt`: original text with word-break hyphens: one where the joined form is more frequent in the list, one where the dashed form is, an obvious compound, a conjunction case (`lärar- och ...`), and a form with no frequency evidence.
    - `parity_upstream_single.tsv` and `parity_upstream_sentences.tsv`: output of `T3.1` for `parity_sample.txt`, with the models in `models/`.
  * **Constraints:** Synthetic text only, no article text. Generated files are committed unedited.
  * **Validation:** `V-5`, `V-11`.
* [x] `T3.3` **Test:** Compare Retriever with the reference files.
  * **Target:** `tests/tagging_parity_test.py` (`NEW`).
  * **Current → required:** No comparison → three tests that skip cleanly without the annotate extra or a complete model folder.
  * **Implementation:**
    - Module level: `pytest.importorskip("stanza")` and `pytest.importorskip("nltk")`. A fixture reads `STANZA_DATADIR`, builds `StanzaTagger(use_gpu=False)`, and calls `pytest.skip` on `FileNotFoundError`.
    - `test_tokens_and_sentence_boundaries_match_upstream`: `SegmenterRepository.sentences_of_tokens` on `parity_sample.txt` gives the same tokens and sentence starts as `parity_upstream_sentences.tsv`.
    - `test_one_sentence_reproduces_the_upstream_tags`: `tag_sentence` of all tokens at once gives the same lemma, POS and XPOS as `parity_upstream_single.tsv`. A mismatch here is a library or version effect, not a sentence effect.
    - `test_per_sentence_tags_differ_from_upstream_only_where_documented`: `tag_sentences` per sentence compared with `parity_upstream_single.tsv`. The set of differing token positions must equal a `DOCUMENTED_DIFFERENCES` mapping in the test, each with a one-line reason. Any other difference fails.
    - Fill `DOCUMENTED_DIFFERENCES` from the first run. Allowed reasons are the per-sentence calls, library version, and the fallback tags.
  * **Constraints:** Tests must not read the sibling repositories or the `data/` folder.
  * **Validation:** `V-5`.
* [x] `T3.4` **Validate:** Run the dehyphenation comparison and record the results.
  * **Target:** `docs/annotation_resources.md`.
  * **Current → required:** → a "Comparison with pyriksprot_tagger" section with the results of every comparison.
  * **Implementation:**
    - Run `--mode dehyphen` for `parity_dehyphen_sample.txt` with `models/word-frequencies.pkl` and an empty state folder. Run `src/dehyphenation.py::SwedishDehyphenator.dehyphen_text` on the same text and frequency list, also with an empty state folder. Diff the outputs.
    - Record: dehyphenation differences with a reason each; the token and sentence comparison result; the number of tokens whose tags differ per sentence versus one sentence; the library effect from `test_one_sentence_reproduces_the_upstream_tags`; and the fallback tags. Upstream writes the model's `upos` and `xpos` unchanged, while Retriever writes `X` for a missing POS and the POS or `X` for a missing XPOS (covered by `tests/tagging_test.py::test_tag_sentence_falls_back_when_stanza_gives_no_lemma_or_tag`). Counting fallbacks in a run is Phase 2.
  * **Constraints:** Do not copy upstream dehyphenation code. If a difference needs a change in tokenization or tagging, stop (see Risks).
  * **Validation:** `V-11`.
* [x] `T3.5` **Change:** Describe the tag sets correctly.
  * **Target:** `src/vrt.py::Token` docstring; `docs/annotation_resources.md`.
  * **Current → required:** `pos` is described as a "Universal part-of-speech tag" → described as the tag the Stanza model returns, SUC-style (for example `NN`, `VB`, `MAD`), with `xpos` the morphosyntactic form (for example `NN.UTR.SIN.IND.NOM`).
  * **Implementation:** List the distinct `pos` and `xpos` values seen in `parity_upstream_single.tsv` in the record and state that they equal the values Retriever produces for the same text. Do not claim a complete tag set.
  * **Validation:** `V-5`, `V-12`.

**Completion evidence:** `V-5` and `V-11` pass, and the comparison section lists every difference with its reason.

### Area 4: Document setup and the base install

**Objective:** The README tells a user how to install the extra and provide the resources, and a base install is shown not to need them.

**Affected code:** `README.md`.

**Dependencies:** Areas 1 to 3 (the README describes their final behavior).

**Tasks:**

* [x] `T4.1` **Change:** Update the annotation section of the README.
  * **Target:** `README.md`, section "Part-of-speech tagged VRT corpus".
  * **Current → required:** One example command → also states the required files, offline loading, where the identity record is, the tag sets, and that the models and frequency list are not distributed.
  * **Implementation:** List the five Stanza files and `resources.json` with their layout under the model folder. Say that `models/` and `data/` are ignored by git. Say that loading uses only the local folder. Link `docs/annotation_resources.md`. Describe `pos` and `xpos` as in `T3.5`. Keep the example command and `--stanza-datadir` / `STANZA_DATADIR` text.
  * **Constraints:** Follow `.github/instructions/readme.instructions.md`. Do not describe behavior from later phases.
  * **Validation:** `V-12`.
* [x] `T4.2` **Test:** Confirm the base install.
  * **Target:** none (check only).
  * **Current → required:** → a sync into a fresh environment lists no torch, Stanza or nltk.
  * **Validation:** `V-10`.

**Completion evidence:** `V-10` and `V-12` pass.

## Acceptance-Criteria Coverage

| Criterion | Task IDs | Validation IDs | Expected evidence |
|---|---|---|---|
| `PH1-AC-1` | `T1.1`, `T1.2`, `T1.3` | `V-1`, `V-6`, `V-7` | Each missing file stops a run before any VRT is written, and a run loads with downloads blocked. |
| `PH1-AC-2` | `T2.1`, `T2.2` | `V-8`, `V-9` | The record matches the files, and no model or list is tracked. |
| `PH1-AC-3` | `T3.1` to `T3.5` | `V-3`, `V-5`, `V-11`, `V-12` | Parity tests pass, and the record explains every difference. |
| `PH1-AC-4` | `T4.1`, `T4.2` | `V-4`, `V-10`, `V-12` | A base sync has no torch, Stanza or nltk, and the README lists the extra and resources. |

## Validation And Testing

| ID | Check and target | Command or method | Covers | Expected result | Baseline |
|---|---|---|---|---|---|
| `V-1` | Resource check and options | `uv run pytest tests/tagging_test.py tests/annotate_cli_test.py` | `PH1-AC-1` | New and existing tests pass | Pass (existing tests only) |
| `V-2` | Full suite | `make test` | Existing behavior | No regressions | Pass (115 passed) |
| `V-3` | Typing and lint | `uv run mypy --strict src tests`, `uv run mypy --strict src scripts`, `uv run ruff check src scripts tests` | All | No issues | Pass. `make typing` fails before this phase (see findings) |
| `V-4` | No dependency change | `git diff --stat -- pyproject.toml uv.lock` | `PH1-AC-4` | No output | Pass (no change yet) |
| `V-5` | Parity tests with real models | `STANZA_DATADIR=$PWD/models uv run --extra annotate pytest tests/tagging_parity_test.py` | `PH1-AC-3` | Three tests pass. Without `STANZA_DATADIR` they skip | Not run: file is `NEW` |
| `V-6` | Missing file in a real run | Copy `models/` to a scratch folder with symlinks, remove `sv/pretrain/conll17.pt`, run `uv run python scripts/annotate_corpus.py <scratch corpus folder> --stanza-datadir <scratch models>` | `PH1-AC-1` | Non-zero exit, the error names `sv/pretrain/conll17.pt`, no `.vrt` file | Not run: depends on `T1.1` |
| `V-7` | Offline run | Same command with the full `models/` and `STANZA_RESOURCES_URL=http://127.0.0.1:9` | `PH1-AC-1` | Run completes and writes a `.vrt` | Fail today (request to `resources_1.15.0.json`); pass expected after `T1.2` |
| `V-8` | Record matches files | `sha256sum` on `models/` files compared with the table, and `cmp` of each against `/data/sparv/models/stanza` | `PH1-AC-2` | All hashes equal and all files identical | Not run: file is `NEW` |
| `V-9` | Nothing tracked | `git ls-files \| grep -E '\.(pt\|pkl)$\|(^\|/)resources\.json$'` and `git check-ignore models data` | `PH1-AC-2` | No `git ls-files` output, both folders listed as ignored | Pass |
| `V-10` | Base install | `UV_PROJECT_ENVIRONMENT=<scratch>/venvbase uv sync --dry-run \| grep -E 'torch\|stanza\|nltk'` | `PH1-AC-4` | No output | Pass |
| `V-11` | Comparison record | Review `docs/annotation_resources.md` against the outputs of `T3.1` runs | `PH1-AC-3` | Each difference has a reason, and the token and sentence result is stated | Not run: file is `NEW` |
| `V-12` | README and docstring | Read `README.md` and `src/vrt.py::Token` for the five files, offline loading, the record link and the tag-set wording | `PH1-AC-3`, `PH1-AC-4` | All present, no "Universal" claim | Fail today (no listing, "Universal" wording) |

## Deliverables

| Deliverable | Target | Task IDs | Completion evidence |
|---|---|---|---|
| Resource check | `src/tagging.py::resolve_stanza_datadir` | `T1.1` | `V-1`, `V-6` |
| Offline loading | `src/tagging.py::StanzaTagger.__init__` | `T1.2` | `V-1`, `V-7` |
| Check and option tests | `tests/tagging_test.py`, `tests/annotate_cli_test.py` | `T1.3` | `V-1` |
| Resource and comparison record | `docs/annotation_resources.md` (`NEW`) | `T2.1`, `T3.4`, `T3.5` | `V-8`, `V-11` |
| Upstream export script | `scripts/dev/export_upstream_tags.py` (`NEW`) | `T3.1` | `V-3`, `V-5` |
| Samples and reference files | `tests/fixtures/parity_sample.txt`, `parity_dehyphen_sample.txt`, `parity_upstream_single.tsv`, `parity_upstream_sentences.tsv` (all `NEW`) | `T3.2` | `V-5`, `V-11` |
| Parity tests | `tests/tagging_parity_test.py` (`NEW`) | `T3.3` | `V-5` |
| Tag-set docstring | `src/vrt.py::Token` | `T3.5` | `V-12` |
| Setup instructions | `README.md` | `T4.1` | `V-12` |

## Progress Tracker

| Area | Status | Dependencies | Notes |
|---|---|---|---|
| Area 1: Stop on missing resources and load offline | Done | None | `V-1`, `V-6`, `V-7` pass |
| Area 2: Record resource identity and provenance | Done | None | `V-8`, `V-9` pass |
| Area 3: Compare with `pyriksprot_tagger` | Done | Areas 1, 2 | `V-5`, `V-11` pass; 1 tagging and 1 dehyphenation difference recorded |
| Area 4: Document setup and the base install | Done | Areas 1 to 3 | `V-10`, `V-12` pass |

## Definition Of Done

- [x] Every acceptance criterion has implementation and validation evidence.
- [x] All work areas and deliverables are complete.
- [x] `V-1` to `V-3` and `V-5` to `V-12` give the expected results, and `V-4` shows no dependency change.
- [x] Existing behavior is regression-tested: `V-2` passes, and `src/tokenization.py`, `src/dehyphenation.py` and the tagging fallbacks are unchanged.
- [x] `README.md` and `docs/annotation_resources.md` match the code.
- [x] The phase plan's Phase 1 readiness and this tracker are updated, and deviations are recorded.
- [x] No unresolved question affects implementation, correctness or validation.

## Execution Evidence

Run on 2026-12-09, branch `pos-tagged-vrt-corpus`.

| ID | Result |
|---|---|
| `V-1` | Pass: 21 passed in `tests/tagging_test.py` and `tests/annotate_cli_test.py` (new tests included). |
| `V-2` | Pass: `make test` gave 122 passed, 2 skipped (the parity tests that need `STANZA_DATADIR`). Baseline was 115 passed. |
| `V-3` | Pass: `mypy --strict src tests`, `mypy --strict src scripts` and `ruff check src scripts tests` report no issues; `ruff format --check` clean after formatting `tests/tagging_test.py`. `make typing` was not run (baseline failure, out of scope). |
| `V-4` | Pass: `git diff --stat -- pyproject.toml uv.lock` is empty. |
| `V-5` | Pass: with `STANZA_DATADIR=$PWD/models`, 3 passed. Without it, 2 skip. |
| `V-6` | Pass: with `sv/pretrain/conll17.pt` removed from a symlinked scratch copy, exit 1, error `is missing: sv/pretrain/conll17.pt`, 0 `.vrt` files. |
| `V-7` | Pass: with `STANZA_RESOURCES_URL=http://127.0.0.1:9` and the full `models/`, the run wrote `one.vrt`. |
| `V-8` | Pass: all six hashes in the record equal `sha256sum` of the files, and `cmp` shows the five Stanza files identical to `/data/sparv/models/stanza`. The frequency list is identical to the `swedeb` copy. |
| `V-9` | Pass: `git ls-files` lists no `.pt`, `.pkl` or `resources.json`; `git check-ignore models data` lists both. |
| `V-10` | Pass: `uv sync --dry-run` into a scratch environment lists no torch, Stanza or nltk. |
| `V-11` | Pass: the record lists the token, sentence, tagging, fallback and dehyphenation results with a reason for each difference. |
| `V-12` | Pass: README lists the five files, offline loading and the record link; `src/vrt.py::Token` and the README no longer say "Universal". |

Deviations:

- The sentence mode of `scripts/dev/export_upstream_tags.py` needed no extra options beyond `tokenize_no_ssplit=False`.
- `pyriksprot_tagger` also has uncommitted changes (listed in `docs/annotation_resources.md`), not only `pyriksprot`.
- `DOCUMENTED_DIFFERENCES` has one entry (token 35). The sample is small; the per-sentence effect on real articles is not measured. This is the decision the proposal owner makes before Phase 5.

## Risks And Open Questions

- **Boundary differences.** If Retriever's tokens or sentence starts differ from the upstream `sentences` output (`test_tokens_and_sentence_boundaries_match_upstream`), stop and report the evidence to the proposal owner. The proposal lists only per-sentence calls, fallback tags and the dehyphenator as intended differences. Do not change tokenization to make the test pass.
- **Library versions.** Retriever uses Stanza 1.15.1 and upstream 1.10.1. `test_one_sentence_reproduces_the_upstream_tags` separates this effect from the per-sentence effect. If it fails, record the differences as a version effect and report it. Do not pin or downgrade Stanza here.
- **Per-sentence tagging.** Upstream tags a whole document as one sentence, and Retriever tags each sentence. Parity with `pyriksprot_tagger` is therefore a documented difference, not an expected equality. The proposal owner decides before Phase 5 whether this is acceptable if the recorded difference is large.
- **Pretraining file.** `pos/full_sv_talbanken.pretrain.pt` is checked but was not needed to load in the probe. It stays in the check to match the tagger configuration. Remove it from the check only if the proposal owner asks.
- **Upstream working tree.** `pyriksprot` has uncommitted changes in `.python-version` and `pyriksprot/sql/version`. The record states this. They do not affect tagging.
- **Stop rule.** If the verified repository state differs from this plan, stop and report the evidence. Do not design a replacement or broaden scope.
