# Part-of-Speech Tagged VRT Corpus

**Status:** Proposed

## Summary

Add an annotation stage to Retriever that turns the extracted article corpus into a Swedish part-of-speech tagged VRT corpus. The stage dehyphenates and tokenizes each article, tags it with Stanza using the Talbanken/SALDO models already used in this project family, and writes one VRT file per article with the positional attributes `word`, `lemma`, `pos`, and `xpos`. The tagging stack is Stanza driven from Retriever, not the Sparv pipeline. Dehyphenation and Swedish tokenization are reused from `pyriksprot` behind a thin adapter, so the annotate step is an optional extra and the base install stays unchanged.

## Problem

The handshake agreement commits the pilot to delivering "two text corpora in plain text and part-of-speech-tagged VRT format" (`docs/handshake_agreement.md`, Deliverables). The plain-text side exists: `retriever` parses the Retriever exports, writes one `.txt` file per article (title, blank line, body), and writes `document_index.csv` with `document_name`, `filename`, `source`, `date`, `media`, `url`, `year`, and `document_id`. The latest run produced 10,945 articles from 50 MB of exports.

Nothing in this repository produces tagged output. The tagging code that already works for Swedish in this project family lives in other repositories:

- `pyriksprot_tagger` tags ParlaClarin protocols with Stanza (`stanza 1.10.1`, `torch 2.7.0` in its environment) using the Talbanken POS model, the SUC lemmatizer, and models under `/data/sparv/models/stanza`.
- `pyriksprot` provides the Swedish dehyphenator (`SwedishDehyphenator`) and a Sparv-derived Swedish tokenizer and sentence splitter (`pyriksprot.foss.sparv_tokenize`) with bundled resources.

Neither repository accepts the article corpus as input, and the corpus builder has no path to tagged output. Without a decided annotation stage, the VRT deliverable has no implementation route.

Two properties of the source text shape the decision. Retriever exports hard-wrap lines mid-sentence, so line breaks must be normalized before tokenization or words are split. The text also contains end-of-line hyphenation (`-\n`), which the dehyphenator resolves using word frequencies and a persistent whitelist.

## Scope

- A command that reads a processed corpus run and its `document_index.csv`.
- Text normalization, Swedish dehyphenation, sentence splitting, and word tokenization.
- Stanza lemma and part-of-speech tagging, producing `word`, `lemma`, `pos`, and `xpos`.
- VRT output per article, with `<text>` and `<s>` structural elements carrying article and sentence metadata.
- A run report and an index that reconcile the VRT output against `document_index.csv`.
- Reproducible reruns: existing VRT files can be skipped, and the report records the model and code versions used.

## Non-Goals

- Changing the plain-text corpus builder, its output layout, or `document_index.csv`.
- Building CWB binaries, registry entries, or a search interface. VRT is the deliverable; CWB encoding is a downstream operation.
- Topic modelling, sentiment classification, neighborhood recognition, or GIS work from the same agreement.
- Training or fine-tuning taggers, or evaluating tagger accuracy against a gold standard.
- Tagging the national-newspaper corpus differently from the local corpus.

## Current Behavior

`retriever.create_corpus` writes `data/processed/<run>/<document_name>.txt` and `data/logs/<run>/document_index.csv`. Each article file starts with the title, then a blank line, then `article_text`; `document_index.csv` is semicolon-delimited and does not contain the body text. The corpus text is normalized only in the narrow sense described above: header lines are separated from the body, configured stop-word prefixes and copyright footers are removed, and optional caption removal is available.

The taggers and dehyphenator referenced in this proposal exist in the sibling repositories and are not importable from a plain `retriever` install (`stanza` and `torch` are absent from its environment).

## Proposed Design

The annotation stage is a second command, `retriever-annotate`, exposed from a new module so the existing single-command `retriever` CLI is unchanged. Tagging dependencies live in an optional `annotate` dependency group, keeping `uv sync` free of `torch`.

```mermaid
flowchart LR
    index["document_index.csv"] --> select["Select articles"]
    select --> normalize["Normalize line breaks"]
    normalize --> dehyphen["Dehyphenate"]
    dehyphen --> split["Sentence split and tokenize"]
    split --> tag["Stanza lemma and PoS"]
    tag --> vrt["Write VRT and report"]
```

### Stage order

1. **Select.** Read the processed folder and `document_index.csv`, and join on `filename`. Articles are processed in `document_id` order so reruns are stable. An article file that is missing from the folder, or a file with no body, is recorded in the report and skipped rather than silently dropped.
2. **Normalize.** Rejoin hard-wrapped lines inside a paragraph and collapse runs of whitespace, preserving blank-line paragraph boundaries. This runs before tokenization so wrapped words are not tagged as separate tokens.
3. **Dehyphenate.** Resolve end-of-line hyphenation with `SwedishDehyphenator`. The whitelist and unresolved-word files are inputs and outputs of the annotation run, so repeated runs converge and manual whitelist edits survive.
4. **Split and tokenize.** Sentence-split and word-tokenize with the Swedish tokenizer from `pyriksprot.foss.sparv_tokenize`. Token text is taken from the source spans, so any later offset check compares against the normalized, dehyphenated text.
5. **Tag.** Pass each sentence to Stanza as a pretokenized sentence, with `processors=tokenize,lemma,pos` configured to accept pretokenized input. One Stanza document per sentence keeps sentence boundaries explicit and avoids relying on Stanza's own sentence splitting over an already split text.
6. **Write VRT.** Emit one file per article with tab-separated token lines and structural elements.

### VRT layout

```text
<text id="0" title="..." source="..." date="..." year="1997" media="print" url="...">
<s id="0">
ord	ord	NN	NN.NEU.SIN.IND.NOM
...
</s>
</text>
```

Rules:

- Positional attributes are `word`, `lemma`, `pos` (UPOS), and `xpos` (SUC). CWB's conventional name for the token form is `word`; the required `text` column is that field.
- Every token line has exactly four tab-separated non-empty fields. A token containing a tab, newline, or other control character is rejected with the article and token identified, not escaped into a corrupt line.
- Attribute values are XML-escaped. `document_name` is the stable `id`; `document_index` fields are copied as attributes rather than invented.
- A sentence with no tokens produces no `<s>` element.

### Modules and dependencies

| Item | Decision |
|---|---|
| CLI | `retriever-annotate`, new `[project.scripts]` entry pointing at `retriever.annotate_corpus:cli` |
| Orchestration | `src/retriever/annotate_corpus.py` |
| VRT serialization | `src/retriever/vrt.py`, no third-party dependency |
| Stanza adapter | `src/retriever/tagging.py`, holds the model paths and pretokenized call |
| Dehyphenation and tokenization | imported from `pyriksprot` behind the adapter, installed only with the `annotate` extra |
| Optional dependency group | `annotate = ["pyriksprot", "stanza", "torch"]` |
| Model directory | `--stanza-datadir`, default from `STANZA_DATADIR`, checked for `resources.json`, `pos/`, and `lem/` before any article is processed |

`pyriksprot` is imported only inside the annotate path, so a base install never loads its configuration system or SQL dependencies. If that dependency becomes impractical, the adapter boundary allows copying `swe_dehyphen.py` and `sparv_tokenize.py` into this repository without changing call sites; that is a fallback, not the first choice.

### Output layout

```text
data/vrt/<run>/
├── <year>/<document_name>.vrt
├── vrt_index.csv
└── run.log
```

`vrt_index.csv` is semicolon-delimited like the other run files and holds `document_name`, `filename`, `year`, `vrt_file`, `num_tokens`, `num_sentences`, `tagger`, `stanza_version`, and `models`. `run.log` records the stage counts, the dehyphenation report, skipped articles, and any token rejection.

## Alternatives Considered

| Option | Why not chosen |
|---|---|
| **Sparv pipeline end to end** | It bundles its own corpus model, config, and export layer and pins Stanza, which is the reason the previous attempt moved to Stanza directly. It would add a large abstraction between the article files and the VRT output for no requirement in this deliverable. Kept as a fallback if a maintained end-to-end pipeline outweighs the pinned tagger. |
| **Stanza's own tokenizer** | Fewer moving parts than the Sparv-derived tokenizer and no vendored NLTK resources, but changes tokenization relative to the earlier Swedish work and splits abbreviations differently. Usable if the tokenizer reuse is blocked; it is not the default. |
| **Plain NLTK tokenization** | Simple and already familiar, but the Swedish Punkt and Treebank tokenizers need separately managed `nltk_data` and handle Swedish abbreviations and compounds less reliably than the SALDO-backed tokenizer. |
| **spaCy** | Easy install and fast, but its Swedish models use UD tags and do not provide the SUC `xpos` used by the rest of this project family, and Swedish lemma quality is weaker for this material. |
| **UDPipe 2** | Provides UPOS and XPOS and avoids `torch`, but adds a non-Python binary dependency and a different failure surface for no gain over the models already on disk. |
| **Tag in `pyriksprot_tagger` and convert** | That CLI expects ParlaClarin XML protocols, not article files. Adapting articles into a fake protocol is more work than owning a small Stanza loop here. |

## Risks And Tradeoffs

- **Python and `torch` compatibility.** Retriever requires Python 3.15; `torch` and `stanza` are installed under Python 3.13 in the sibling environment. Whether wheels exist for 3.15 at implementation time is unverified. Mitigation: keep the annotate extra optional, and allow the annotate command to run in a separate environment whose interpreter is known to support the models.
- **Licensing of the dehyphenator.** `pyriksprot/dehyphenation/swe_dehyphen.py` states that it is heavily influenced by a GPLv3 project. Importing it as a runtime dependency avoids copying source into this repository, but the licensing position for redistribution must be decided before the extra is published or bundled.
- **Dehyphenation quality.** A corpus-derived frequency list is sparse for exactly the rare compounds that need resolution. The whitelist persists, so quality improves over runs, but the first run needs review of the unresolved list.
- **Tokenizer and tagger disagree on segmentation.** Stanza receives tokenized sentences, so a bad sentence split limits tagging quality. The run report exposes sentence counts to make this visible.
- **Determinism.** Stanza inference is deterministic for a fixed model and version, but model or version changes alter output. The index records both, and reruns are compared per file.
- **Volume.** 10,945 articles is small enough for a single-process batched run; per-article multiprocessing with `torch` is likely to cost more than it saves and is not part of this design.
- **Newspaper text is noisy.** Captions, bylines, and OCR-like artifacts remain unless captions were removed in the corpus step. Tagging does not clean them, and the report should not imply otherwise.

## Testing And Validation

Unit level:

- VRT serialization: escaping, attribute copying, sentence wrapping, rejection of tokens containing tabs or newlines.
- Normalization: hard-wrapped lines rejoined, paragraph boundaries preserved, end-of-line hyphenation handed to the dehyphenator.
- Index reconciliation: a missing article file and an empty body are reported and skipped, not silently ignored.
- Selection: `document_id` ordering and rerun skipping.

Integration level:

- A small fixture corpus with known hyphenated compounds, abbreviations, punctuation, and a wrapped line, checked for exact VRT output.
- A round-trip check that the concatenated `word` fields, whitespace-normalized, match the normalized dehyphenated body except for documented tokenizer splits.
- A sample that `cwb-encode` accepts with `-P word -P lemma -P pos -P xpos` and `-S text:0+id+title+source+date+year+media+url -S s:0+id`.

Run level:

- Article count in VRT equals the row count in `document_index.csv` minus reported skips.
- Empty `lemma` or `pos` values: zero.
- Token rejection count: zero, or itemized in `run.log`.
- Dehyphenation report present and internally consistent: resolved plus left-dashed plus unresolved equals the detected dashed forms.

## Acceptance Criteria

- `P-AC-1` `retriever-annotate` writes one VRT file per included article, and the count equals the `document_index.csv` rows minus the articles listed as skipped.
- `P-AC-2` Every token line has exactly four tab-separated, non-empty fields in the order `word`, `lemma`, `pos`, `xpos`.
- `P-AC-3` Every article is inside one `<text>` element with `id`, `title`, `source`, `date`, `year`, and `media`; every sentence is inside one `<s>` element whose `id` is unique within the file.
- `P-AC-4` The whitespace-normalized concatenation of `word` fields equals the whitespace-normalized dehyphenated article body, and the run report states the number of differences, which is zero or itemized.
- `P-AC-5` Dehyphenation runs before tokenization, and `run.log` reports resolved forms, forms left dashed, and forms added to the whitelist; `--no-dehyphen` produces the untransformed variant and is recorded in the index.
- `P-AC-6` A rerun over the same input with the same model versions produces identical VRT files, or `run.log` lists every file that differed.
- `P-AC-7` `vrt_index.csv` contains one row per VRT file with document, token, and sentence counts and the tagger and model identifiers.
- `P-AC-8` `cwb-encode` accepts a sample of the produced VRT with the declared positional and structural attributes, and a CQP query over the sample returns tokens.
- `P-AC-9` `uv sync` installs no torch or stanza; the annotation extra is opt-in and documented in `README.md`.
- `P-AC-10` A missing article file, an empty body, or a token containing a tab or newline appears in `run.log` with the identifying document, and does not abort the run.

## Planning Handoff

**Confirmed decisions**

- Stanza is the tagger; the Sparv pipeline is not adopted.
- VRT positional attributes are `word`, `lemma`, `pos`, `xpos`.
- Output is one VRT file per article, grouped by year, with `<text>` and `<s>` structure.
- The annotate stage is a separate optional CLI; the existing corpus CLI and its outputs are unchanged.

**Constraints and behavior to preserve**

- `create_corpus.py` behavior and `document_index.csv` columns remain as they are.
- The base install must not gain `torch`.
- Existing article files are read-only input; the annotation stage writes only under its own output folder.

**Expected validation outcomes**

- Exact-output fixture tests for normalization and VRT serialization.
- A sample CWB encode and query.
- A full-run count reconciliation and a dehyphenation report consistent with its inputs.

**Open questions and the phase that must resolve them**

| Question | Phase |
|---|---|
| Which interpreter and dependency versions will run Stanza, given Python 3.15 and the 3.13 environment where models currently work? | 1 |
| What is the licensing position for the GPLv3-influenced dehyphenator: runtime dependency on `pyriksprot`, vendoring, or replacement? | 1 |
| Which word-frequency file drives dehyphenation: a pyriksprot-produced list, a corpus-derived list, or a maintained Swedish frequency resource? | 1 |
| Is `xpos` (SUC) required by downstream consumers, or is UPOS sufficient? | 2 |
| Do the `<text>` and `<s>` attribute names match what InfraVis, the JupyterLab topic-model application, or CWB encoding expects? | 2 |
| Is corpus-wide dehyphenation state (whitelist, unresolved) shared across runs or kept per run? | 3 |

## Recommended Delivery Order

1. VRT serializer and normalization, with unit tests, no tagger.
2. Stanza adapter and pretokenized tagging, with a fixture corpus.
3. CLI orchestration, index, run report, and skip handling.
4. Dehyphenation integration and reporting.
5. Full-corpus run, CWB sample encode, and README documentation.

## Open Questions

The open questions are the table in Planning Handoff. No question blocks starting the serializer and normalization work, which are independent of the tagger and dehyphenator decisions.

## Final Recommendation

Build the annotate stage as an optional `retriever-annotate` command that uses Stanza with the existing Talbanken and SUC models, reuses `pyriksprot`'s Swedish dehyphenator and tokenizer behind a local adapter, and writes one VRT file per article with `word`, `lemma`, `pos`, and `xpos` under `<text>` and `<s>` structural elements. This keeps the base tool lean, matches the tagging stack that already works on Swedish in this project family, and produces a VRT corpus that CWB can encode without a second conversion step.
