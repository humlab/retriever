# Part-of-Speech Tagged VRT Corpus: Phase Plan

Source proposal: [Part-of-Speech Tagged VRT Corpus](POS_TAGGED_VRT_CORPUS.md) (status: Accepted)

## Summary

This plan takes the existing annotation pipeline from plain, unreconciled VRT output to the two newspaper corpora delivered as structured, tagged VRT.

It first checks the resources and the tagging against `pyriksprot_tagger`, then adds indexed runs, structured VRT and reproducible reruns, and ends by fixing the dehyphenation state and running both corpora.

## Problem

The VRT files have no document or sentence structures, a run is not checked against the corpus index, and the models, frequency list and dehyphenation state are not yet verified for a repeatable run.

## Scope

Covers the changes to the annotation command and pipeline, resource validation, the comparison with `pyriksprot_tagger`, and the production runs for both newspaper corpora.

Does not cover changes to the corpus builder, CWB registry entries or a search interface, model training, accuracy evaluation, or the other deliverables in the [handshake agreement](../handshake_agreement.md).

## Current Position

- `scripts/annotate_corpus.py` annotates a folder or zip of `.txt` files and writes one plain VRT file per document into a single run folder, with `vrt_index.csv` and `run.log`.
- The index is read only when it is inside the source. A folder run of the corpus builder writes `document_index.csv` to its log folder, so it is not picked up.
- Files are processed in filename order. Empty bodies and failed documents are logged, but not reconciled. A token that cannot be written fails its whole document.
- `vrt_index.csv` records counts, metadata, the tagger name and the model folder, but no model versions or dehyphenation choice.
- The dehyphenator updates its whitelist and unresolved forms as it decides, and the command writes them back to the folder it read them from.
- Each run writes into its own timestamped folder under the output folder, so earlier runs are never overwritten.
- The model folder check covers the lemma and POS files only.
- `models/` holds the Stanza files, `resources.json` and `word-frequencies.pkl`.
- The parliamentary dehyphenation state is missing. `data/dehyphen/` does not exist, and the folders named in the `pyriksprot_tagger` configurations are not on this machine.
- `cwb-encode` and `cqp` are installed.
- The `Token` docstring in `src/vrt.py` calls `pos` a universal tag. The proposal says this is not verified for the configured model.

## Phase Plan

### Phase 1: Resource Validation And Upstream Comparison

**Goal**

Show that the configured resources load together and that tagging matches `pyriksprot_tagger`, or record where it does not.

**Focus**

- check every file the Stanza setup needs before processing starts
- record the provenance and version of the models and the frequency list
- compare dehyphenation, sentence and token boundaries, lemmas, POS and XPOS
- establish what the `pos` column contains

**Depends On**

- the files in `models/`
- a runnable `pyriksprot_tagger` environment (not yet verified)

**Outputs**

- resource validation and recorded resource identities
- a comparison record listing parity and each intentional difference
- documented resource setup

**Acceptance Criteria**

- `PH1-AC-1` (from `P-AC-12`) A run stops before processing when a required model, pretraining file or manifest is missing.
- `PH1-AC-2` (from `P-AC-12`) Provenance and identity are recorded for the models, manifest and frequency list, and no model or frequency file is tracked or packaged.
- `PH1-AC-3` (from `P-AC-11`) Comparisons on representative synthetic text show parity or document each difference, including per-sentence Stanza calls and fallback tags.
- `PH1-AC-4` (from `P-AC-9`) A base `uv sync` installs neither torch nor Stanza, and `README.md` documents the annotation extra and required resources.

**Validation Milestones**

- `VM-1` Missing-resource cases fail before any document is processed (`PH1-AC-1`).
- `VM-2` The resource record and comparison record are reviewed (`PH1-AC-2`, `PH1-AC-3`).
- `VM-3` A clean base install is inspected and the README followed (`PH1-AC-4`).

**Task-Plan Handoff**

- Source criteria: `P-AC-9`, `P-AC-11`, `P-AC-12`.
- Stanza and the existing migrated components are fixed; `pyriksprot` is not a runtime dependency.
- Compare both tools from the same starting state. An empty state is enough until the parliamentary state is available.
- A difference that calls for different tokenization or tagging behavior goes back to the proposal owner before Phase 5.

**Readiness**

Implemented on 2026-12-09; evidence is in [the Phase 1 task plan](POS_TAGGED_VRT_CORPUS_PHASE_1_TASK_PLAN.md).

### Phase 2: Indexed Runs And Run Reporting

**Goal**

Reconcile every run against the selected index rows and report what happened to each one.

**Focus**

- require a document index for every run, including one stored outside the source folder
- select in `document_id` order, match by `filename`, apply the limit to the selected rows
- report missing, empty, unindexed and failed articles, and exit with an error when any selected row is skipped
- refuse repeated `document_id` or `filename` values
- report rejected tokens, fallback tags, token span differences and dehyphenation counts at default verbosity
- add model identifiers, versions and the dehyphenation choice to `vrt_index.csv`

**Depends On**

- Phase 1 resource identities

**Outputs**

- indexed runs with reconciliation in `run.log`
- the extended `vrt_index.csv`

**Acceptance Criteria**

- `PH2-AC-7` (from `P-AC-1`) A run without a document index, with an index lacking `document_id`, `filename`, `source`, `date`, `year` or `media`, or with repeated `document_id` or `filename` values, stops before processing and says what is wrong.
- `PH2-AC-1` (from `P-AC-1`) Selected rows equal produced VRT files plus itemized skips, with and without a limit.
- `PH2-AC-8` (from `P-AC-1`) A run that skips any row or produces no file exits with an error.
- `PH2-AC-2` (from `P-AC-10`) A missing article, empty body or rejected token is logged with its document identity, and other articles are still processed.
- `PH2-AC-3` (from `P-AC-2`) Every token line has four non-empty fields in the order `word`, `lemma`, `pos`, `xpos`, and fallback tags are counted.
- `PH2-AC-4` (from `P-AC-4`) The report gives the number of token span differences and names each affected document.
- `PH2-AC-5` (from `P-AC-5`) Dehyphenation runs before tokenization and `run.log` reports detected, resolved, left-dashed and whitelist-added forms. `--no-dehyphen` passes the body unchanged.
- `PH2-AC-6` (from `P-AC-7`) `vrt_index.csv` has one row per VRT file with document identity, counts, tagger, model identifiers and dehyphenation choice.

**Validation Milestones**

- `VM-4` Fixture runs with missing, empty, unindexed and failing articles reconcile and exit with an error, and runs without a usable index stop (`PH2-AC-1`, `PH2-AC-2`, `PH2-AC-7`, `PH2-AC-8`).
- `VM-5` Output and report checks pass on fixtures, and detected equals resolved plus left-dashed (`PH2-AC-3` to `PH2-AC-6`).

**Task-Plan Handoff**

- Source criteria: `P-AC-1`, `P-AC-2`, `P-AC-4`, `P-AC-5`, `P-AC-7`, `P-AC-10`.
- A document index must exist for every run. Folder and zip input remain supported.
- Article files are read-only and the corpus builder is unchanged.
- A rejected token skips its article, as today, and the skip is itemized.
- The exit code is the only run status; there is no separate status report.

**Readiness**

Implemented on 2026-12-09; evidence is in [the Phase 2 task plan](POS_TAGGED_VRT_CORPUS_PHASE_2_TASK_PLAN.md).

### Phase 3: Structured VRT

**Goal**

Write each article as a `<text>` element with `<s>` sentences, grouped by year, and keep plain VRT available.

**Focus**

- text attributes and sentence IDs
- escaping of attribute values and, in structured output, of token lines
- rejection of tabs, line breaks and other control characters
- a CWB encode and query on a sample

**Depends On**

- Phase 2 indexed metadata and reporting

**Outputs**

- structured VRT and the plain VRT option
- a verified CWB attribute declaration
- updated format documentation

**Acceptance Criteria**

- `PH3-AC-1` (from `P-AC-3`) Each article has one `<text>` with `id`, `title`, `source`, `date`, `year`, `media` and, when available, `url`; each non-empty sentence has an `<s>` with an ID unique in the file.
- `PH3-AC-2` (from `P-AC-3`) The plain option produces the same format as today.
- `PH3-AC-3` (from `P-AC-2`) Structured token lines keep four non-empty fields, and a rejected token is logged with its document and token.
- `PH3-AC-4` (from `P-AC-8`) CWB encodes a structured sample with the declared attributes, and a CQP query returns tokens, including text with `<`, `>`, `&` and quotes.

**Validation Milestones**

- `VM-6` Exact-output fixtures pass for both formats (`PH3-AC-1` to `PH3-AC-3`).
- `VM-7` The CWB sample encodes and returns query results (`PH3-AC-4`).

**Task-Plan Handoff**

- Source criteria: `P-AC-2`, `P-AC-3`, `P-AC-8`.
- Positional attributes and one file per article grouped by year are fixed.
- Assumption: token lines are XML-escaped, following the `pyriksprot` VRT exporter. That exporter has no sentence structures, so `<s>` has no upstream form to match.
- A document index always exists (Phase 2), so `<text>` attributes and year grouping come from it. Plain VRT stays an explicit option.

**Readiness**

Implemented on 2026-12-09; evidence is in [the Phase 3 task plan](POS_TAGGED_VRT_CORPUS_PHASE_3_TASK_PLAN.md).

### Phase 4: Reproducible Reruns And Fixed Starting State

**Goal**

Make a run repeatable and keep the fixed starting dehyphenation state unchanged.

**Focus**

- record input, code, options, models, frequency list and initial state identity
- run against a copy of the fixed state and never write back to the original
- compare two runs by their run records and VRT files

**Depends On**

- Phase 1 resource identities
- Phase 3 output format

**Outputs**

- a run record that two runs can be compared by
- production behavior that leaves the fixed state unchanged

**Acceptance Criteria**

- `PH4-AC-1` (from `P-AC-6`) A rerun with the same recorded inputs, on the same machine and package versions, produces identical VRT files. A difference fails the check.
- `PH4-AC-2` (from `P-AC-13`) A production run records the starting state identity, works on a copy, and leaves the original files byte-for-byte unchanged.

**Validation Milestones**

- `VM-8` A repeated fixture run gives identical VRT files, and a changed input is visible in the run record (`PH4-AC-1`).
- `VM-9` State files are compared before and after a run (`PH4-AC-2`).

**Task-Plan Handoff**

- Source criteria: `P-AC-6`, `P-AC-13`.
- The preparatory pass still updates a state; a production run updates only its copy.
- Dehyphenation decisions depend on documents processed earlier in the same run. A fixed starting state and `document_id` order make them repeatable; no existing output is reused, so an interrupted run is rerun.

**Readiness**

Ready for a task plan.

### Phase 5: Fixed Dehyphenation State And Production Corpora

**Goal**

Fix the dehyphenation state from one pass through both corpora and deliver both as tagged VRT.

**Focus**

- verify the parliamentary starting state and frequency list
- run one preparatory pass through both corpora and preserve the result as a version
- run, reconcile and spot-check both corpora
- record the checks performed for the researchers

**Depends On**

- Phases 1 to 4
- both processed corpora with their `document_index.csv`
- the parliamentary dehyphenation state
- the suitability decision below

**Outputs**

- the fixed dehyphenation state version
- two tagged VRT corpora with indexes and run logs
- a summary of validation checks and results

**Acceptance Criteria**

- `PH5-AC-1` (from `P-AC-13`) One preparatory pass through both corpora produces the fixed state, and both production runs record it and leave it unchanged.
- `PH5-AC-2` (from `P-AC-1`) Both production runs reconcile against their index rows.
- `PH5-AC-3` (from `P-AC-6`) A rerun of the production inputs gives identical VRT files.
- `PH5-AC-4` (from `P-AC-12`) Resources are identified before the runs, and the delivered files contain no model or frequency list.

**Validation Milestones**

- `VM-10` The state version and both run logs are reviewed (`PH5-AC-1`, `PH5-AC-2`, `PH5-AC-4`).
- `VM-11` The production rerun comparison is recorded (`PH5-AC-3`).

**Task-Plan Handoff**

- Source criteria: `P-AC-1`, `P-AC-6`, `P-AC-12`, `P-AC-13`.
- Retriever source restrictions apply to the delivered corpora.
- Blocking question: where is the parliamentary dehyphenation state, and can the current dehyphenator read it?
- Blocking question: are the parliamentary frequency list and state suitable for newspaper text? The check is a recorded qualitative review of a sample of real articles from both corpora.
- Before distribution, confirm that the models' and frequency list's usage terms allow distributing annotated output.

**Readiness**

Requires the parliamentary state and a suitability decision.

## Cross-Phase Rules

- Keep folder and zip input and plain VRT working, with a document index.
- Do not modify article files or the corpus builder.
- Keep `models/` and `data/` untracked, and torch and Stanza optional.
- Use synthetic text in tests and comparison records.
- Update `README.md` in the phase that changes the behavior it describes.
- Before distributing the code, resolve whether the dehyphenator or remaining historical copies of the previous GPLv3-influenced implementation need licensing or attribution changes.

## Validation Strategy

- Phases 2 to 4 use fixtures with a stand-in tagger, plus type checking and linting.
- Phase 1 and the Phase 3 CWB check use the real models and tools on small synthetic samples.
- Phase 5 uses the full corpora: reconciliation, spot checks and a rerun comparison.

## Final Recommendation

Start Phases 1 and 2. In parallel, locate the parliamentary dehyphenation state, so Phase 5 is not held up.
