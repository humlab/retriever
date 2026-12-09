# Phase 3 Task Plan: Structured VRT

## Phase Summary

**Goal:** Write each article as a `<text>` element with `<s>` sentences, grouped by year, and keep plain VRT available.

**Readiness:** Validated. **Status:** Implemented on 2026-12-09; evidence is in Implementation Evidence below.

**Sources:** [Proposal](POS_TAGGED_VRT_CORPUS.md) (`P-AC-2`, `P-AC-3`, `P-AC-8`) and [Phase 3 of the phase plan](POS_TAGGED_VRT_CORPUS_PHASE_PLAN.md). Related: [Phase 1 task plan](POS_TAGGED_VRT_CORPUS_PHASE_1_TASK_PLAN.md), [Phase 2 task plan](POS_TAGGED_VRT_CORPUS_PHASE_2_TASK_PLAN.md).

**Dependencies:** Phase 2 (indexed metadata, itemized skips, `InvalidTokenError`). Phase 2 is marked implemented in the phase plan, but its changes are still uncommitted in the working tree. Build on that working tree; see Risks.

**Constraints:**

- Positional attributes stay `word`, `lemma`, `pos`, `xpos`, in that order.
- Each article gets one file, in a folder named after its year. Every run has a document index (Phase 2), so `<text>` attributes and the year come from the index row.
- Plain VRT stays available as an explicit option, with the same file content as today.
- Token lines in structured output are XML-escaped with the same five entities as `pyriksprot.utility.xml_escape`. That exporter writes no sentence elements, so there is no upstream `<s>` form to match.
- Tests use synthetic text and a stand-in tagger. The base install keeps working without Stanza, torch and nltk. The CWB check with real models uses a small synthetic corpus.
- Article files are read-only. `scripts/prepare_retriever_corpus.py` is not changed.

**Plan decisions** (these fill in details the phase plan leaves open and do not change its fixed decisions):

- Structured VRT is the default. `--plain` selects plain VRT.
- Both formats write `<run folder>/<year>/<document_name>.vrt`. In `vrt_index.csv`, `vrt_file` holds this path relative to the run folder, for example `2020/one.vrt`. `--plain` keeps today's file content, not today's flat layout. One layout for both formats keeps the index and the CWB input the same whichever format is chosen.
- `load_document_index` refuses a `year` value that is not four digits, because `year` becomes a folder name. Every `year` value in the real index is four digits (see Repository Findings).
- The `<text>` attributes are `id` (`document_name`), `title` (the title line of the article file, as `vrt_index.csv` already records it), then `source`, `date`, `year`, `media` from the index row, and `url` only when it is not empty.
- The `<s>` ID is `<document_name>-<n>`, where `n` counts the non-empty sentences of the file from 1.
- A token field holding any Unicode control character (category `Cc`, which covers tab, line feed and carriage return), or U+2028 or U+2029, is rejected in both formats. An attribute value has each run of whitespace or control characters replaced by one space and is then escaped, so a title is never rejected.

**Acceptance criteria**

1. `PH3-AC-1` (from `P-AC-3`) Each article has one `<text>` with `id`, `title`, `source`, `date`, `year`, `media` and, when available, `url`; each non-empty sentence has an `<s>` with an ID unique in the file.
2. `PH3-AC-2` (from `P-AC-3`) The plain option produces the same format as today.
3. `PH3-AC-3` (from `P-AC-2`) Structured token lines keep four non-empty fields, and a rejected token is logged with its document and token.
4. `PH3-AC-4` (from `P-AC-8`) CWB encodes a structured sample with the declared attributes, and a CQP query returns tokens, including text with `<`, `>`, `&` and quotes.

## Repository Findings

**Repository basis:** branch `pos-tagged-vrt-corpus`, commit `cce1aa9`, planning date 2026-12-09. The uncommitted Phase 2 implementation in `src/`, `scripts/`, `tests/` and `README.md`, and the Phase 2 status updates in the phase plan and the Phase 2 task plan, were read and treated as the starting state.

| Evidence | Finding | Planning implication |
|---|---|---|
| `src/vrt.py::to_vrt`, `write_vrt` | `to_vrt` writes one tab-separated line per token and nothing else. `write_vrt(filename, text)` creates the parent folder and writes `to_vrt(text)`. | Keep `to_vrt` unchanged for plain output. Add a structured serializer and let `write_vrt` choose between the two (`T1.3`). |
| `src/vrt.py::validate_token`, `FORBIDDEN_IN_TOKEN`, `InvalidTokenError` | Rejects an empty field, or a field that holds `\t`, `\n` or `\r`, with `"<name> holds a tab or a line break in token ..."`. Other control characters pass. | Widen the check to control characters (`T1.2`). The message changes, so update the tests that match it. |
| `src/vrt.py::Token`, `Sentence`, `TaggedText` | `TaggedText` holds only sentences. A sentence can have no tokens; `to_vrt` then writes nothing for it (`test_to_vrt_skips_a_sentence_without_tokens`). | Take the text attributes as a separate argument instead of changing `TaggedText`. Skip empty sentences when numbering `<s>` (`T1.3`). |
| `src/pipeline.py::Document.metadata`, `index_fields`, `select_documents` | `metadata` is the index row with empty values dropped. `index_fields` returns `source`, `date`, `year`, `media`, `url`. `title` is the title line of the article file. | Add `Document.text_attributes()` built from these fields (`T2.2`). |
| `src/pipeline.py::load_document_index`, `REQUIRED_INDEX_COLUMNS` | Checks that the six columns are present, that `filename` and `document_id` do not repeat, and that `document_id` values are whole numbers. Values in the other columns are not checked. | Add a check that `year` is four digits (`T2.1`). |
| `src/pipeline.py::annotate_corpus` | Writes `folder / f"{document.document_name}.vrt"` and records `vrt_file` as that name. Catches `ValueError`; an `InvalidTokenError` becomes the skip `rejected token: <error>`, logged at error level with `document_id` and `filename`. | Write to `<year>/<document_name>.vrt` and pass the text attributes unless the run is plain (`T2.3`). The rejected-token log already names the document and, through the error message, the token. |
| `scripts/annotate_corpus.py::main` | Typer options include `dehyphen: bool = True` (`--dehyphen/--no-dehyphen`). Calls `annotate_corpus(source, run_folder, tagger, index, dehyphenator=..., limit=...)`. | Add `plain: bool = False` the same way and pass it on (`T2.4`). |
| `data/local_press_climate_20261202.zip`, `document_index.csv` (read-only) | 10,945 rows. `source`, `date`, `year`, `media`, `url` and `document_name` are never empty, and `year` runs from `1997` to `2016`. 440 `title` values hold `<`, `>`, `&` or `"`. | The year check passes on real data. Escaping titles is required, not a corner case. |
| `pyriksprot/utility.py::XML_ESCAPES`, `xml_escape` (sibling repository) | Translates `<`, `>`, `&`, `'`, `"` to `&lt;`, `&gt;`, `&amp;`, `&apos;`, `&quot;`. `workflows/export_vrt.py` escapes token lines with it and raises `NotImplementedError` for sentence tags. | Use the same five entities (`T1.1`). |
| `cwb-encode`, `cwb-makeall`, `cqp` (CQP 3.5.0) in `/usr/local/bin` | During planning, a hand-written structured sample was encoded with `cwb-encode -c utf8 -x -s -B -d <data> -R <registry>/sample -P lemma -P pos -P xpos -S text:0+id+title+source+date+year+media+url -S s:0+id`. `cwb-makeall` validated it. CQP returned `A&B`, `<c>`, `"` and `it's` as decoded words, with the title decoded from `&amp;`, `&lt;`, `&gt;`, `&quot;`, `&apos;`. A `<text>` without `url` encoded with an empty `text_url`. `-F` reads a single folder. | Use this declaration (`T3.1`, `V-5`). Pipe the files of all year folders into `cwb-encode` on standard input. |
| `models/` | Holds `lem/`, `pos/`, `sv/`, `resources.json` and `word-frequencies.pkl` (Phase 1). | `V-5` can run the real tagger. |
| `tests/vrt_test.py` | 13 tests on `to_vrt`, `validate_token` and `write_vrt`, including `test_to_vrt_leaves_the_token_text_as_it_is` (no escaping in plain VRT). | Keep the plain tests. Add structured tests beside them (`T1.4`). |
| `tests/annotate_corpus_test.py` | `_run` calls `annotate_corpus` with the default format. Tests read `output / "one.vrt"` and assert `vrt_file == ["one.vrt", "two.vrt"]`. `test_annotate_corpus_writes_one_vrt_and_one_index_row_per_document` asserts `"<" not in written`. `test_output_is_plain_verticalized_text` and `test_to_vrt_of_a_tagged_document_matches_what_was_written` check exact plain output. | With structured output as the default, these tests get `plain=True` or new paths (`T2.5`). |
| `tests/annotate_cli_test.py` | Tests glob `*/one.vrt` under the output folder. `test_main_stops_before_writing_when_a_model_file_is_missing` asserts `list(output.glob("*/*.vrt")) == []`. Index rows use `year="2020"`. | Change to `*/2020/one.vrt` and `**/*.vrt`, so the empty-output assertion still covers year folders (`T2.5`). |
| `README.md`, section "Part-of-speech tagged VRT corpus"; module table row for `src/vrt.py` | Describes plain VRT only ("The files carry no structural elements"), the `vrt_file` column and a flat run folder. The table says `Plain VRT serialization`. | Update (`T4.1`). |
| `Makefile::annotate` | `uv run python scripts/annotate_corpus.py data/processed`. It does not name the format. | No change; it gets the structured default. |
| Baselines | `make test`: 151 passed, 2 skipped. Focused `vrt`, `annotate_corpus` and `annotate_cli` tests: 65 passed. `uv run ruff check src scripts tests`: passed. `uv run mypy --strict src tests` and `uv run mypy --strict src scripts`: passed. `make typing`: fails with "Source file found twice under different module names" (known since Phase 1). | Use the split mypy commands in `V-3`. Do not fix `make typing` here. |

## Scope

**In scope**

- A structured VRT serializer with `<text>` and `<s>` elements, XML-escaped token lines and attribute values.
- Rejecting control characters in token fields.
- One file per article under a year folder, for both formats, with `vrt_file` updated to match.
- A `--plain` option on the command and a `plain` argument on `annotate_corpus`.
- A check that `year` can be a folder name.
- An automated CWB encode test that skips when CWB is not installed, and one CWB check on real-model output.
- README and module docstrings for the new format, the layout and the CWB declaration.

**Out of scope**

- Run records, reproducible reruns and the fixed dehyphenation state (Phase 4).
- CWB registry entries or encoded corpora as deliverables. CWB is only used to check the output.
- Changes to tokenization, tagging, dehyphenation, reconciliation or the `vrt_index.csv` columns.
- Fixing `make typing`.

**Affected components:** `src/vrt.py`, `src/pipeline.py`, `scripts/annotate_corpus.py`, `tests/vrt_test.py`, `tests/annotate_corpus_test.py`, `tests/annotate_cli_test.py`, `README.md`. The output layout of `data/vrt/<run>/` and the `vrt_file` values change. No dependency, configuration or data contract with the corpus builder changes.

## Work Breakdown

### Area 1: Add the structured serializer

**Objective:** `src/vrt.py` writes a tagged document as plain or structured VRT and rejects token fields that cannot be written on one line.

**Affected code:** `src/vrt.py::validate_token`, `FORBIDDEN_IN_TOKEN`, `to_vrt`, `write_vrt`, module docstring; new `XML_ESCAPES`, `escape_xml`, `attribute_value`, `TEXT_ATTRIBUTES`, `to_structured_vrt` (all `NEW` in `src/vrt.py`); `tests/vrt_test.py`.

**Dependencies:** None.

**Tasks:**

* [x] `T1.1` **Change:** Add escaping for token text and attribute values.
  * **Target:** `src/vrt.py`, `NEW` `XML_ESCAPES`, `escape_xml(value: str) -> str`, `attribute_value(value: str) -> str`.
  * **Current → required:** No escaping → `escape_xml` turns `&`, `<`, `>`, `"`, `'` into `&amp;`, `&lt;`, `&gt;`, `&quot;`, `&apos;` with `str.translate`, the same table as `pyriksprot.utility.XML_ESCAPES`. `attribute_value` first replaces each run of whitespace or control characters (`[\s\x00-\x1f\x7f-\x9f]+`) with one space, strips the ends, then calls `escape_xml`.
  * **Constraints:** `pyriksprot` is not imported; the table is copied. With one `str.translate` call, `&` in the input is never escaped twice.
  * **Validation:** `V-1` (`T1.4` tests).
* [x] `T1.2` **Change:** Reject control characters in token fields.
  * **Target:** `src/vrt.py::validate_token`, `FORBIDDEN_IN_TOKEN` (replaced).
  * **Current → required:** Tab, `\n` and `\r` are rejected → any character with `unicodedata.category(char) == "Cc"`, or U+2028 or U+2029, is rejected. The message becomes `f"{name} holds a tab, line break or other control character in token {token.word!r}: {value!r}"`. Empty fields are still rejected with `empty <name> in token ...`.
  * **Constraints:** The check applies to both formats. It still raises `InvalidTokenError`, so `annotate_corpus` keeps reporting it as `rejected token`.
  * **Validation:** `V-1`.
* [x] `T1.3` **Change:** Write structured VRT.
  * **Target:** `src/vrt.py`, `NEW` `TEXT_ATTRIBUTES: tuple[str, ...] = ("id", "title", "source", "date", "year", "media", "url")`, `NEW` `to_structured_vrt(text: TaggedText, attributes: dict[str, str]) -> str`; `write_vrt`.
  * **Current → required:** Plain output only → structured output when attributes are given:
    1. Raise `ValueError` if `attributes` has no non-empty `id`. A key that is not in `TEXT_ATTRIBUTES` also raises `ValueError`.
    2. Open with `<text` followed by each name in `TEXT_ATTRIBUTES` order as `name="<attribute_value(value)>"`. Always write `id`, `title`, `source`, `date`, `year` and `media`, even when the value is empty. Write `url` only when it is not empty. Close the tag with `>`.
    3. For each sentence with at least one token, number it `n` from 1, write `<s id="<attribute_value(id)>-<n>">`, then one line per token: `validate_token(token)` and the four `escape_xml` fields joined by tabs, then `</s>`. Sentences without tokens are skipped and not numbered.
    4. End with `</text>`. Every line ends with `\n`. A document without tokens is written as the `<text>` line and `</text>`.
    5. Change `write_vrt(filename: str | Path, text: TaggedText, attributes: dict[str, str] | None = None) -> None`: `None` writes `to_vrt(text)`, otherwise `to_structured_vrt(text, attributes)`.
  * **Constraints:** `to_vrt` is unchanged, so plain output is byte-for-byte the same. Validation runs before the file is written, so a rejected token leaves no file.
  * **Validation:** `V-1`, `V-4`, `V-5`.
* [x] `T1.4` **Test:** Cover the serializer.
  * **Target:** `tests/vrt_test.py`.
  * **Implementation:** Keep the existing plain tests. Update the two parametrized cases and `test_to_vrt_refuses_a_broken_token` to match `holds a tab, line break or other control character`. Add:
    - `test_to_structured_vrt_writes_text_and_sentence_elements`: two sentences, attributes with all seven names; assert the exact string, including `<s id="one-1">` and `<s id="one-2">`.
    - `test_to_structured_vrt_leaves_out_an_empty_url`: `url=""` and no `url` key both give a `<text>` line without `url=`.
    - `test_to_structured_vrt_numbers_only_non_empty_sentences`: sentences `[]`, `[a]`, `[]`, `[b]` → `-1` and `-2`, no empty `<s>`.
    - `test_to_structured_vrt_escapes_token_fields`: tokens `A&B`, `<c>`, `"`, `it's` → `A&amp;B`, `&lt;c&gt;`, `&quot;`, `it&apos;s` in all four fields where present.
    - `test_to_structured_vrt_escapes_and_flattens_attribute_values`: title `'Tom & "Jerry" <x>\n\tny rad'` → `title="Tom &amp; &quot;Jerry&quot; &lt;x&gt; ny rad"`.
    - `test_to_structured_vrt_needs_an_id`: missing or empty `id` → `ValueError`; unknown key → `ValueError`.
    - `test_validate_token_refuses_a_control_character`: parametrized over `"\x00"`, `"\x1b"`, `"\x85"`, `"\u2028"` → `InvalidTokenError`.
    - `test_to_structured_vrt_refuses_a_broken_token`: `InvalidTokenError` naming the token.
    - `test_write_vrt_writes_structured_vrt_with_attributes`: file content equals `to_structured_vrt(...)`; without attributes it equals `to_vrt(...)`.
  * **Validation:** `V-1`.

**Completion evidence:** `V-1` passes the tests above, and the existing plain `to_vrt` tests pass unchanged.

### Area 2: Write structured files by year from the pipeline and the command

**Objective:** A run writes `<year>/<document_name>.vrt` in structured VRT by default and in plain VRT with `--plain`.

**Affected code:** `src/pipeline.py::load_document_index`, `Document`, `annotate_corpus`, module docstring; `scripts/annotate_corpus.py::main`, module docstring; `tests/annotate_corpus_test.py`, `tests/annotate_cli_test.py`.

**Dependencies:** Area 1.

**Tasks:**

* [x] `T2.1` **Change:** Refuse a `year` that cannot be a folder name.
  * **Target:** `src/pipeline.py::load_document_index`.
  * **Current → required:** `year` values are not checked → after the duplicate checks, rows whose `year` does not match `^\d{4}$` raise `ValueError(f"{location} has year values that are not four digits: {...}")`, listing up to five of them.
  * **Constraints:** The check runs before the models are loaded, like the other index checks (PH2-AC-7). `year` stays a string column.
  * **Validation:** `V-1`.
* [x] `T2.2` **Change:** Build the `<text>` attributes from a document.
  * **Target:** `src/pipeline.py::Document`, `NEW` method `text_attributes(self) -> dict[str, str]`.
  * **Current → required:** None → returns `{"id": self.document_name, "title": self.title, **self.index_fields()}`. The keys match `vrt.TEXT_ATTRIBUTES`; `url` is empty when the row has none.
  * **Validation:** `V-1`.
* [x] `T2.3` **Change:** Write by year, in the chosen format.
  * **Target:** `src/pipeline.py::annotate_corpus`.
  * **Current → required:** Writes `<folder>/<document_name>.vrt` in plain VRT → takes a new keyword argument `plain: bool = False`. Sets `vrt_file = f"{document.metadata['year']}/{document.document_name}.vrt"` and calls `write_vrt(folder / vrt_file, tagged, None if plain else document.text_attributes())`. `vrt_file` in `vrt_index.csv` holds this relative path. The `logger.debug` line names it.
  * **Constraints:** Skip handling, reconciliation, the `RunReport` and the `vrt_index.csv` columns do not change. `InvalidTokenError` from either format is still a `rejected token` skip, logged with `document_id`, `filename` and the token. Add `plain` to the docstring.
  * **Validation:** `V-1`, `V-5`.
* [x] `T2.4` **Change:** Add `--plain` to the command.
  * **Target:** `scripts/annotate_corpus.py::main`.
  * **Current → required:** No format option → `plain: bool = False` after `dehyphen`, passed as `annotate_corpus(..., plain=plain)`. Docstring: "Write plain VRT, one token per line with no `<text>` or `<s>` elements. Defaults to False, which writes structured VRT." Update the module docstring to name the year folders. Add `logger.info(f"VRT format: {'plain' if plain else 'structured'}")` next to the `dehyphen:` line, so `run.log` records the choice.
  * **Validation:** `V-1`, `V-5`.
* [x] `T2.5` **Test:** Cover both formats through the pipeline and the command.
  * **Target:** `tests/annotate_corpus_test.py`, `tests/annotate_cli_test.py`.
  * **Implementation:**
    - In `tests/annotate_corpus_test.py`, change paths to `output / "2020" / "<name>.vrt"` and `vrt_file` to `["2020/one.vrt", "2020/two.vrt"]`. Remove the `"<" not in written` assertion from `test_annotate_corpus_writes_one_vrt_and_one_index_row_per_document`. Pass `plain=True` in `test_output_is_plain_verticalized_text` and `test_to_vrt_of_a_tagged_document_matches_what_was_written`, keep their exact expected strings, and assert that the file is under `2020/`.
    - `test_every_token_line_has_four_non_empty_fields`: glob `**/*.vrt`, ignore lines starting with `<`, and assert that the remaining lines have four non-empty fields in both formats (parametrize over `plain`).
    - `NEW` `test_annotate_corpus_writes_structured_vrt_by_default`: the `corpus_folder` fixture with `url="https://example.org/1"` on row 0; assert the exact content of `2020/one.vrt` (one `<text>` with all seven attributes, `<s id="one-1">` and `<s id="one-2">`) and that `2020/two.vrt` has no `url=`.
    - `NEW` `test_annotate_corpus_groups_files_by_year`: rows with years `2019` and `2020` → `2019/one.vrt`, `2020/two.vrt`, and the same `vrt_file` values.
    - `NEW` `test_annotate_corpus_escapes_markup_in_structured_vrt`: an article with title `Tom & "Jerry" <x>` and body `AT&T säger <hej> "nu".`; assert `&amp;`, `&lt;`, `&gt;`, `&quot;` in the `<text>` line and in the token lines, and no unescaped `&` outside an entity.
    - `NEW` `test_annotate_corpus_logs_a_rejected_token_in_structured_vrt`: `FakeTagger(reject_on="reject")` on `mixed_corpus` with the default format; assert the `rejected token` skip, `filename=rejected.txt` and `'reject'` in `caplog.text`, and no `2020/rejected.vrt`.
    - `NEW` `test_load_document_index_refuses_a_year_that_is_not_four_digits`: parametrized over `""`, `"20"`, `"../x"` → `ValueError` matching `year`.
    - In `tests/annotate_cli_test.py`, change `*/one.vrt` to `*/2020/one.vrt` and `*/*.vrt` to `**/*.vrt`. `NEW` `test_main_writes_plain_vrt_with_the_plain_option`: `plain=True`; the file has no line starting with `<`, and `run.log` holds `VRT format: plain`. Extend `test_main_reports_at_default_verbosity` with `VRT format: structured`.
  * **Validation:** `V-1`, `V-2`.

**Completion evidence:** `V-1` and `V-2` pass. With the default format, every written file starts with `<text ` and ends with `</text>`. With `plain=True`, the content equals the Phase 2 output.

### Area 3: Check the output with CWB

**Objective:** CWB encodes structured output with the declared attributes, and CQP returns tokens holding `<`, `>`, `&` and quotes.

**Affected code:** `tests/vrt_test.py` (new test); no source change.

**Dependencies:** Areas 1 and 2.

**Tasks:**

* [x] `T3.1` **Test:** Encode a structured sample when CWB is installed.
  * **Target:** `tests/vrt_test.py`, `NEW` `test_cwb_encodes_and_queries_structured_vrt`.
  * **Implementation:** Mark with `pytest.mark.skipif(shutil.which("cwb-encode") is None or shutil.which("cwb-makeall") is None or shutil.which("cqp") is None, reason="CWB is not installed")`. Write two files with `write_vrt(..., attributes)` under `tmp_path / "vrt" / "2019"` and `"2020"`, one without `url`. Use tokens `A&B`, `<c>`, `"` and `it's`, and a title with `&`, `<`, `>` and `"`. Pipe the concatenated files, sorted by path, into `subprocess.run(["cwb-encode", "-c", "utf8", "-x", "-s", "-B", "-d", data, "-R", registry / "sample", "-P", "lemma", "-P", "pos", "-P", "xpos", "-S", "text:0+id+title+source+date+year+media+url", "-S", "s:0+id"], input=..., check=True)`. Run `cwb-makeall -r <registry> -V SAMPLE` with `check=True`. Run `cqp -c -r <registry>` with input `SAMPLE;\nset PrintStructures "text_title, s_id";\nshow +lemma +pos;\nA = [word="A&B"];\ncat A;\nB = [word="<c>"];\ncat B;\nC = [word="\\""];\ncat C;\n`. Assert that stdout holds `A&B/a&b`, `<c>`, the decoded title and an `s_id` value of the form `<id>-1`.
  * **Constraints:** All CWB files go under `tmp_path`. No CWB package is added to `pyproject.toml`.
  * **Validation:** `V-4`.
* [x] `T3.2` **Check:** Encode real-model output.
  * **Target:** No repository file. Evidence goes into this plan's implementation evidence.
  * **Implementation:** Run `V-5` and record the commands and the CQP output.
  * **Validation:** `V-5`.

**Completion evidence:** `V-4` passes (not skipped) on this machine, and `V-5` shows the decoded tokens and attributes.

### Area 4: Update the documentation and trackers

**Objective:** The README and the docstrings describe the shipped format, layout, option and CWB declaration.

**Affected code:** `README.md`; module docstrings of `src/vrt.py`, `src/pipeline.py` and `scripts/annotate_corpus.py`; the `Token.pos` docstring is unchanged (Phase 1 already corrected it).

**Dependencies:** Areas 1 to 3.

**Tasks:**

* [x] `T4.1` **Change:** Describe structured VRT.
  * **Target:** `README.md` section "Part-of-speech tagged VRT corpus" and the module table row for `src/vrt.py`; the three module docstrings.
  * **Implementation:**
    - Table row: `Plain and structured VRT serialization`.
    - Replace "Each run writes one `.vrt` file per document" with the `<year>/<document_name>.vrt` layout.
    - Replace the plain-VRT bullet with a short structured example, the `<text>` attributes, the `<s>` ID form, the escaping of tokens and attributes, and `--plain` for the old content. Keep the `pos`/`xpos` description.
    - In the skip bullet, change "holds a tab or line break" to "holds a tab, line break or other control character".
    - State that `vrt_file` is the path relative to the run folder.
    - Add the `cwb-encode` command and attribute declaration from `T3.1`, with `cat` over `<run>/*/*.vrt` as input, as the way to check or encode a run.
    - Add `VRT format:` to the list of default `run.log` lines.
    - `src/vrt.py` module docstring: both formats. `src/pipeline.py` and `scripts/annotate_corpus.py`: year folders and `--plain`.
  * **Validation:** `V-6`.
* [x] `T4.2` **Change:** Record completion.
  * **Target:** this plan's Progress Tracker, Definition Of Done and an Implementation Evidence section; Phase 3 **Readiness** in [the phase plan](POS_TAGGED_VRT_CORPUS_PHASE_PLAN.md).
  * **Implementation:** Mark the areas Done with their validation IDs, record the `V-*` results and any deviations, and set Phase 3 readiness to "Implemented on <date>; evidence is in [the Phase 3 task plan](POS_TAGGED_VRT_CORPUS_PHASE_3_TASK_PLAN.md)."
  * **Validation:** `V-6`.

**Completion evidence:** `V-6` passes, and the tracker and the phase plan show Phase 3 as done.

## Acceptance-Criteria Coverage

| Criterion | Task IDs | Validation IDs | Expected evidence |
|---|---|---|---|
| `PH3-AC-1` | `T1.3`, `T1.4`, `T2.2`, `T2.3`, `T2.5` | `V-1`, `V-5` | Exact-output tests show one `<text>` with the six attributes and `url` only when present, and `<s id="<document_name>-<n>">` for each non-empty sentence. Real-model files have the same shape. |
| `PH3-AC-2` | `T1.3`, `T2.3`, `T2.4`, `T2.5` | `V-1`, `V-2` | `test_output_is_plain_verticalized_text` and `test_to_vrt_of_a_tagged_document_matches_what_was_written` pass with `plain=True` and their Phase 2 expected strings; the `to_vrt` tests in `tests/vrt_test.py` pass unchanged. |
| `PH3-AC-3` | `T1.2`, `T1.3`, `T1.4`, `T2.3`, `T2.5` | `V-1` | Structured token lines have four non-empty tab-separated fields; a control character is rejected; the rejected-token skip names `document_id`, `filename` and the token. |
| `PH3-AC-4` | `T1.1`, `T3.1`, `T3.2`, `T4.1` | `V-4`, `V-5` | `cwb-encode` and `cwb-makeall` succeed with the declaration in `T3.1`; CQP returns `A&B`, `<c>`, `"` and the decoded title. |

## Validation And Testing

| ID | Check and target | Command or method | Covers | Expected result | Baseline |
|---|---|---|---|---|---|
| `V-1` | Focused tests | `uv run pytest tests/vrt_test.py tests/annotate_corpus_test.py tests/annotate_cli_test.py` | `PH3-AC-1` to `PH3-AC-3` | New and updated tests pass | Pass (65 passed, current tests only) |
| `V-2` | Full suite | `make test` | Existing behavior | No regressions | Pass (151 passed, 2 skipped) |
| `V-3` | Typing and lint | `uv run mypy --strict src tests`, `uv run mypy --strict src scripts`, `uv run ruff check src scripts tests`, `uv run ruff format --check src scripts tests` | All | No issues | Pass (`ruff format --check`: 21 files already formatted). `make typing` fails before this phase |
| `V-4` | CWB fixture test | `uv run pytest tests/vrt_test.py -k cwb -rs` | `PH3-AC-4` | 1 passed, not skipped | Not run: depends on `T3.1`. The planning sample in Repository Findings encoded and queried |
| `V-5` | Real-model sample and CWB | 1. In the scratch folder, write `corpus/one.txt` (title `Tom & "Jerry" <x>`, body `AT&T säger <hej> till "alla". Det är bra.`), `corpus/two.txt` (title `It's`, body `Ett stycke.`), and `corpus/document_index.csv` (semicolons, `utf-8-sig`) with rows `0;one.txt;Kuriren;2019-05-01;2019;webb;https://example.org/1` and `1;two.txt;Kuriren;2020-12-04;2020;webb;` under the header `document_id;filename;source;date;year;media;url`. 2. `STANZA_DATADIR=$PWD/models uv run --extra annotate python scripts/annotate_corpus.py <scratch>/corpus --output-folder <scratch>/vrt --no-dehyphen`. 3. `cat <scratch>/vrt/*/*/*.vrt \| cwb-encode -c utf8 -x -s -B -d <scratch>/cwb/data -R <scratch>/cwb/registry/sample -P lemma -P pos -P xpos -S text:0+id+title+source+date+year+media+url -S s:0+id`, then `cwb-makeall -r <scratch>/cwb/registry -V SAMPLE`. 4. `cqp -c -r <scratch>/cwb/registry` with `SAMPLE; set PrintStructures "text_title, text_year, s_id"; A = [word="AT&T"]; cat A; B = [word="<"]; cat B; C = [word="\""]; cat C;` 5. Repeat step 2 with `--plain` into `<scratch>/vrt-plain` | `PH3-AC-1`, `PH3-AC-4` | Exit 0; `2019/one.vrt` and `2020/two.vrt` start with `<text ` and hold `<s id="one-1">`; `cwb-makeall` validates; CQP prints the token rows with the decoded title and year; the plain run's files hold no `<` at line start and `run.log` says `VRT format: plain` | Not run: depends on Areas 1 and 2. CWB 3.5.0 and the models are present |
| `V-6` | README, docstrings and trackers | Read `README.md` and the three module docstrings for the layout, `<text>` attributes, `<s>` IDs, escaping, `--plain`, `vrt_file` and the CWB command; read this tracker and the Phase 3 readiness | `PH3-AC-1`, `PH3-AC-2`, `PH3-AC-4` | All present and matching the code | Fail today (plain VRT only) |
| `V-7` | No dependency change | `git diff --stat -- pyproject.toml uv.lock` | Base install | No output | Pass |

`V-5` uses synthetic text only. Write its output under the scratch folder, not to `data/`, and do not commit it.

## Deliverables

| Deliverable | Target | Task IDs | Completion evidence |
|---|---|---|---|
| Escaping | `src/vrt.py::XML_ESCAPES`, `escape_xml`, `attribute_value` (`NEW`) | `T1.1` | `V-1` |
| Control-character check | `src/vrt.py::validate_token` | `T1.2` | `V-1` |
| Structured serializer | `src/vrt.py::TEXT_ATTRIBUTES`, `to_structured_vrt` (`NEW`), `write_vrt` | `T1.3` | `V-1`, `V-4`, `V-5` |
| Year check | `src/pipeline.py::load_document_index` | `T2.1` | `V-1` |
| Text attributes | `src/pipeline.py::Document.text_attributes` (`NEW`) | `T2.2` | `V-1` |
| Year folders and format choice | `src/pipeline.py::annotate_corpus` | `T2.3` | `V-1`, `V-5` |
| `--plain` option and `VRT format:` line | `scripts/annotate_corpus.py::main` | `T2.4` | `V-1`, `V-5` |
| Tests | `tests/vrt_test.py`, `tests/annotate_corpus_test.py`, `tests/annotate_cli_test.py` | `T1.4`, `T2.5`, `T3.1` | `V-1`, `V-2`, `V-4` |
| Documentation | `README.md`, module docstrings | `T4.1` | `V-6` |
| Status | this plan, `POS_TAGGED_VRT_CORPUS_PHASE_PLAN.md` Phase 3 readiness | `T4.2` | `V-6` |

## Implementation Evidence

Run on 2026-12-09, branch `pos-tagged-vrt-corpus`, on top of commit `92b86e2` (Phase 2 was committed before this work started, so the "Phase 2 is uncommitted" risk no longer applies).

| ID | Command or method | Result |
|---|---|---|
| `V-1` | `uv run pytest tests/vrt_test.py tests/annotate_corpus_test.py tests/annotate_cli_test.py` | Pass: 91 passed (baseline 65) |
| `V-2` | `make test` | Pass: 177 passed, 2 skipped (baseline 151 passed, 2 skipped) |
| `V-3` | `uv run mypy --strict src tests`, `uv run mypy --strict src scripts`, `uv run ruff check src scripts tests`, `uv run ruff format --check src scripts tests` | Pass: no mypy issues in 16 and 11 files; Ruff: all checks passed, 21 files already formatted. `make typing` was not run; it failed before this phase |
| `V-4` | `uv run pytest tests/vrt_test.py -k cwb -rs` | Pass: 1 passed, not skipped (CWB 3.5.0 in `/usr/local/bin`) |
| `V-5` | Steps 1 to 5 as written, output in the session scratchpad; step 4 also queried `[word="<hej>"]` and `[word="Ett"]` | Pass, with the two notes below. The structured run exited 0 and wrote `2019/one.vrt` and `2020/two.vrt`; `one.vrt` starts with `<text id="one" title="Tom &amp; &quot;Jerry&quot; &lt;x&gt;" ... url="https://example.org/1">` and holds `<s id="one-1">` and `<s id="one-2">`; `two.vrt` has `title="It&apos;s"` and no `url=`; `vrt_file` is `2019/one.vrt` and `2020/two.vrt`. `cwb-encode` exited 0 and `cwb-makeall` reported `validating REVCORP ... OK`. CQP printed `<text_title Tom & "Jerry" <x>><text_year 2019><s_id one-1>: <AT&T> säger <hej> till " alla "`, the `<hej>` and both `"` matches with the same title, year and `s_id`, and `<text_title It's><text_year 2020><s_id two-1>` for `Ett`. The `--plain` run exited 0, wrote the same two year-folder paths, had no `<text>` or `<s>` line, and `run.log` holds `VRT format: plain` (the structured run's holds `VRT format: structured`) |
| `V-6` | Read `README.md` and the module docstrings of `src/vrt.py`, `src/pipeline.py` and `scripts/annotate_corpus.py` | Pass: the year-folder layout, `<text>` attributes, `<s>` IDs, escaping, `--plain`, `vrt_file` as a relative path, the year check, the control-character skip, the `VRT format:` line and the `cwb-encode` command are described |
| `V-7` | `git diff --stat -- pyproject.toml uv.lock` | Pass: no output |

Criteria with supporting evidence: `PH3-AC-1` (`test_to_structured_vrt_writes_text_and_sentence_elements`, `test_annotate_corpus_writes_structured_vrt_by_default`, `V-5` files), `PH3-AC-2` (`test_output_is_plain_verticalized_text` and `test_to_vrt_of_a_tagged_document_matches_what_was_written` with their Phase 2 strings and `plain=True`, the unchanged `to_vrt` tests, `V-5` plain run), `PH3-AC-3` (`test_every_token_line_has_four_non_empty_fields` in both formats, `test_validate_token_refuses_a_control_character`, `test_annotate_corpus_logs_a_rejected_token_in_structured_vrt`), `PH3-AC-4` (`V-4`, `V-5`).

**Deviations**

- `V-5` step 4: the tokenizer keeps `<hej>` as one token, so the planned query `[word="<"]` returns no match. The added query `[word="<hej>"]` returns it with the decoded title, so the criterion is still shown on real-model output.
- `V-5` expected result: one line of the plain `2019/one.vrt` starts with `<`. It is the token line `<hej>	<hej>	PM	PM.NOM`, written unescaped as plain VRT always has; no line is a `<text>` or `<s>` element.
- `tests/annotate_cli_test.py`: besides the globs named in `T2.5`, two tests read `run / "one.vrt"` directly; they now read `run / "2020" / "one.vrt"`.
- `tests/vrt_test.py` has two tests beyond `T1.4`: `test_to_structured_vrt_writes_an_article_without_tokens_as_an_empty_text` (step 4 of `T1.3`) and `test_write_vrt_writes_no_file_for_a_broken_token` (the `T1.3` constraint that a rejected token leaves no file).

## Progress Tracker

| Area | Status | Dependencies | Notes |
|---|---|---|---|
| Area 1: Add the structured serializer | Done | None | `V-1` passes |
| Area 2: Write structured files by year from the pipeline and the command | Done | Area 1 | `V-1`, `V-2` pass; `V-5` shows the year folders |
| Area 3: Check the output with CWB | Done | Areas 1, 2 | `V-4` passes without skipping; `V-5` decodes tokens and attributes |
| Area 4: Update the documentation and trackers | Done | Areas 1 to 3 | `V-6` passes |

## Definition Of Done

- [x] Every acceptance criterion has the evidence listed in the coverage table.
- [x] All work areas and deliverables are complete.
- [x] `V-1` to `V-3`, `V-6` and `V-7` pass, `V-4` passes without being skipped, and `V-5` shows the expected CQP output.
- [x] Preserved behavior is regression-tested: plain file content (`test_output_is_plain_verticalized_text`, the `to_vrt` tests), reconciliation and skips, `--no-dehyphen`, whitelist persistence and the `vrt_index.csv` columns.
- [x] `README.md` and the module docstrings match the code.
- [x] This tracker and the phase plan's Phase 3 status are updated, and deviations are recorded.
- [x] No unresolved question affects implementation, correctness or validation.

## Risks And Open Questions

- **Phase 2 is uncommitted.** This plan was verified against the working tree, which holds the Phase 2 changes. Commit Phase 2 first, or implement Phase 3 on the same working tree, so the two phases can be reviewed separately.
- **Layout change for plain output.** `--plain` keeps today's file content but writes it under year folders, and `vrt_file` gains the year prefix. A script that expects `<run>/<name>.vrt` must change. Nothing in this repository reads that path apart from the tests listed in `T2.5` (verified with `grep`).
- **Stricter token check.** Control characters other than tab and line breaks are now rejected in both formats. This can add `rejected token` skips that Phase 2 would have written. Each one is logged with the document and token, and the run exits with an error, so none is lost silently.
- **Title source.** `title` comes from the article file, not the index `title` column. Both are written by the corpus builder from the same article. `vrt_index.csv` already uses the file title.
- **CWB is not a project dependency.** `V-4` skips where CWB is missing, so CI without CWB does not check `PH3-AC-4`. `V-5` on this machine is the evidence for the criterion.
- **Stop rule.** If the verified repository state differs from this plan, stop and report the evidence. Do not design a replacement or broaden scope.
