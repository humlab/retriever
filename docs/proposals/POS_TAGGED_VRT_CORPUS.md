# Part-of-Speech Tagged VRT Corpus

**Status:** Proposed

## Summary

Complete Retriever's existing annotation pipeline to deliver a lemmatized and part-of-speech tagged VRT corpus. Use the paper-based Swedish dehyphenator and migrated tokenizer and tag with the same Stanza models and principles as `pyriksprot_tagger`. The output is one VRT file per article with `word`, `lemma`, `pos`, and `xpos`.

The pipeline already produces plain VRT. This proposal adds the structure, resource provisioning, reconciliation, and validation needed for the pilot deliverable; it does not propose another annotation implementation.

## Problem

The [handshake agreement](../handshake_agreement.md) calls for two corpora in plain text and part-of-speech-tagged VRT. Retriever can already annotate documents, but its VRT has no document or sentence structures, and a run is not reconciled against the corpus index. The provisioned models and candidate frequency list also need to be validated for a reproducible run.

## Scope

- Complete the existing annotation command for a processed corpus and its `document_index.csv`.
- Retain Swedish dehyphenation, sentence splitting, tokenization, and Stanza lemma and POS tagging.
- Add structured VRT, index reconciliation, run reporting, and reproducible reruns.
- Identify and provision the resources needed to run the migrated code.

## Non-Goals

- Changing the plain-text corpus builder, its output layout, or `document_index.csv`.
- Building CWB binaries, registry entries, or a search interface; CWB encoding is a validation step.
- Training models, gold-standard accuracy evaluation, or the agreement's topic modelling, sentiment, neighborhood, and GIS work.
- Adopting the Sparv pipeline or tagging the two newspaper corpora differently.

## Current Behavior

- [`scripts/prepare_retriever_corpus.py`](../../scripts/prepare_retriever_corpus.py) writes article files and a separate index under the run's log folder. Its zip option includes the index with the articles.
- [`scripts/annotate_corpus.py`](../../scripts/annotate_corpus.py) calls [`src/pipeline.py`](../../src/pipeline.py) for a folder or zip. It reads an index only when it is inside that source, otherwise proceeds without metadata; files are selected by filename, not index order.
- [`src/dehyphenation.py`](../../src/dehyphenation.py) implements the method described in the [parliamentary corpus paper](https://aclanthology.org/2020.parlaclarin-1.2/). It rejoins lines within paragraphs and dehyphenates before the migrated Swedish sentence splitter and tokenizer in [`src/tokenization.py`](../../src/tokenization.py). Forms not decided by rules or the whitelist remain unresolved when frequency evidence is absent or tied. The CLI can disable dehyphenation and keeps the whitelist and unresolved forms between runs.
- [`src/tagging.py`](../../src/tagging.py) uses the same named lemma, POS, and pretraining models as `pyriksprot_tagger`, but sends each externally tokenized sentence to Stanza rather than registering its Sparv tokenizer variant. It substitutes a lowercased word for a missing lemma, `X` for a missing POS, and POS or `X` for a missing XPOS.
- [`src/vrt.py`](../../src/vrt.py) writes four non-empty tab-separated fields without `<text>` or `<s>` elements. The annotation index contains metadata and counts, but not model versions or reconciliation results. The default log level omits the informational run and dehyphenation summaries.
- The `annotate` extra already declares NLTK, Stanza, and torch; the base dependencies do not. The project is run from a checkout rather than through the proposed `retriever-annotate` entry point.

## Proposed Design

Extend the existing annotation command and pipeline rather than adding a second CLI or importing `pyriksprot` at runtime. Preserve its ability to annotate generic folder and zip inputs; require an index for an indexed corpus run and make the separately stored folder-run index available to it without changing the builder.

For an indexed run, select articles in `document_id` order, match files by `filename`, and report missing files, empty bodies, unindexed files, and annotation failures. A limit applies to the selected rows; reconciliation uses that selected set. Existing input files remain read-only.

Keep the current order: dehyphenation rejoins wrapped lines within each paragraph, then the migrated tokenizer splits sentences and words, and Stanza tags each pretokenized sentence. With `--no-dehyphen`, retain the current untransformed-body behavior. Record the choice in the index. Compare the migrated processing with `pyriksprot_tagger` on the same text and resources; per-sentence Stanza calls and fallback tags are differences that need explicit validation, not assumed parity.

The adapter copies Stanza's `word.upos` into `pos` and `word.xpos` into `xpos`. A local CPU smoke test with the configured models returned values such as `PN` and `VB` in `pos`; do not describe that column as guaranteed UPOS without validating the model's tag set. Report missing-tag fallbacks so non-empty fields are not mistaken for model-produced tags.

### VRT layout

Write one VRT per article grouped by year. Each file has one `<text>` element whose `id` is `document_name`, with `title`, `source`, `date`, `year`, `media`, and, when available, `url` from the corpus. Each non-empty sentence has an `<s>` element with an ID unique within the file. Escape attribute values and reject token fields containing tabs, line breaks, or other control characters, identifying the document and token in the log. Preserve plain VRT as an explicit option for existing generic-corpus users.

The semicolon-delimited `vrt_index.csv` records the input identity, output path, document metadata, token and sentence counts, tagger and model identifiers, versions, and dehyphenation choice. `run.log` records selection and skip counts, rejected tokens, fallback tags, and the dehyphenation report even at the default verbosity. Record enough information about the input, code, options, models, frequency list, and initial dehyphenation state to compare runs. Reuse an existing VRT only when it matches those inputs; otherwise regenerate it or report the difference.

### Resources to provision

| Resource | Current position and proposed action |
|---|---|
| Swedish tokenizer and sentence models | `bettertokenizer.sv`, `bettertokenizer.sv.saldo-tokens`, and `punkt-nltk-svenska.pickle` are tracked in `src/resources/` and match the `pyriksprot` copies. No further copy is needed. |
| Stanza models | The configured files are `lem/sv_suc_lemmatizer.pt`, `pos/full_sv_talbanken_tagger.pt`, and `pos/full_sv_talbanken.pretrain.pt`. These files and `resources.json` are copied from `/data/sparv/models/stanza` into the ignored `models/` folder. An offline test also required `sv/pretrain/conll17.pt`, which is copied there. Use `--stanza-datadir models` or set `STANZA_DATADIR` to that folder. Verify the manifest and model versions together. |
| Word frequencies | `models/word-frequencies.pkl` is a copy of the Swedish parliamentary debates frequency list. Pass it with `--word-frequencies models/word-frequencies.pkl`; the default location is `data/dehyphen/word-frequencies.pkl`. Validate the file and its suitability for newspaper text before a production run. Without a frequency file, the current code warns and uses rules and the whitelist. |
| Dehyphenation state | The current pipeline creates a whitelist and unresolved files. Start from the parliamentary debates state and make one preparatory pass through both newspaper corpora to stabilize the state. Preserve the result as a fixed version and record its identity. Verify that the starting state is available before the pass. |
| Python dependencies | NLTK, Stanza, and torch are declared in the optional extra; they are installed dependencies, not files to copy from the sibling repositories. |

The models and frequency list are local resources and will not be redistributed. `models/` and `data/` are ignored. The current model-folder check validates the lemma and POS files but not the pretraining files or `resources.json`; validate all resources required by the chosen Stanza setup before processing.

## Alternatives Considered

| Option | Why not chosen |
|---|---|
| **Sparv pipeline end to end** | Adds its corpus and export machinery when the migrated tokenizer and Stanza adapter already provide the intended processing. |
| **Stanza's own tokenizer** | Simpler integration, but would change the tokenization basis and require a new comparison with the existing Swedish pipeline. |
| **Tag in `pyriksprot_tagger` and convert** | Its CLI targets ParlaClarin protocols rather than article files. |

## Risks And Tradeoffs

- **Licensing and provenance.** The replacement dehyphenator was independently drafted from the published method. Local refs and the GitHub `climate` branch were rewritten to remove the previous implementation, which stated that it was heavily influenced by GPLv3 code. Historical copies and cached commits may remain. Review the replacement and any remaining copies before distribution; the models and frequency list will not be redistributed.
- **Resource and runtime compatibility.** A synthetic CPU smoke test loaded the shared models with the existing Python 3.15 environment, but that does not establish parity, deployment portability, or full-corpus performance. Validate the selected versions and resources together.
- **Dehyphenation quality and repeatability.** Accept the risk that the fixed state may leave forms unresolved or preserve incorrect decisions. The parliamentary debates state may help with shared vocabulary, but its effect on newspaper text is unverified. A rerun must identify its fixed starting state.
- **Output compatibility.** Adding structures changes plain VRT. Preserve the existing format as an explicit option and validate the structured format with downstream tooling.
- **Segmentation and noisy text.** Sentence boundaries and remaining bylines, captions, or OCR-like artifacts can affect tags. The annotation stage does not clean them.

## Testing And Validation

- Test structured VRT escaping, sentence boundaries, field validation, indexed selection, skip reporting, and preservation of plain VRT.
- Compare dehyphenation, sentence and token boundaries, lemmas, and tags with `pyriksprot_tagger` on representative synthetic text using the same model and starting resources. Document any intended differences.
- Check token spans against the text passed to tokenization, accounting for punctuation splits and whitespace rather than comparing space-joined tokens literally with the body.
- Encode a structured VRT sample with CWB and query tokens. Reconcile a corpus run against its selected index rows and verify a rerun against the recorded inputs.
- Check that detected dehyphenation forms equal resolved plus left-dashed forms; unresolved forms are a subset of those left dashed, not an additional category.
- Verify that production runs start from the fixed dehyphenation state, record its identity, and do not modify that version.

## Acceptance Criteria

- `P-AC-1` The existing annotation command produces one VRT per successfully processed selected index row; selected rows equal produced files plus itemized skips, including when a limit is used.
- `P-AC-2` Every token line has exactly four non-empty tab-separated fields in the order `word`, `lemma`, `pos`, `xpos`; fallback tags are counted in the report.
- `P-AC-3` Each structured article has one `<text>` with `id`, `title`, `source`, `date`, `year`, and `media`; each non-empty sentence has an `<s>` with an ID unique within the file. Plain VRT remains available.
- `P-AC-4` Token spans account for the non-whitespace characters of the body passed to tokenization in order; the report gives the number of differences and identifies each affected document.
- `P-AC-5` Dehyphenation precedes tokenization; `run.log` reports detected, resolved, left-dashed, and whitelist-added forms. `--no-dehyphen` passes the untransformed body and is recorded in the index.
- `P-AC-6` A rerun with the same recorded inputs, models, versions, options, and initial dehyphenation state produces identical VRT files, or `run.log` identifies every differing file. Existing files are reused only when their inputs match.
- `P-AC-7` `vrt_index.csv` has one row per output VRT with its document identity, token and sentence counts, tagger, model identifiers, and dehyphenation choice.
- `P-AC-8` CWB accepts a structured sample with the declared positional and structural attributes, and a CQP query returns tokens.
- `P-AC-9` A base `uv sync` does not install torch or Stanza; the annotation extra and required resources are documented in `README.md`.
- `P-AC-10` A missing article, empty body, or rejected token is logged with its document identity and does not abort processing of other articles.
- `P-AC-11` Representative comparisons with `pyriksprot_tagger` using the same resources establish token, lemma, POS, and XPOS parity or document each intentional difference.
- `P-AC-12` The selected Stanza models, manifest, and dehyphenation frequency resource are available and identified before a production run; their provenance is recorded, and the models and frequency list are excluded from distributed artifacts.
- `P-AC-13` One preparatory pass through both newspaper corpora produces a fixed dehyphenation state version. Production runs start from that version, record its identity, and do not modify it.

## Planning Handoff

**Confirmed decisions**

- Stanza is the tagger; the Sparv pipeline is not adopted. Use the existing migrated components and annotation CLI.
- Follow the tag semantics and structure used by `pyriksprot_tagger`. The Retriever pilot is the only current consumer; generalization can be considered later.
- VRT positional attributes are `word`, `lemma`, `pos`, `xpos`; structured output is one file per article grouped by year.
- Starting from the parliamentary debates state, use one pass through both newspaper corpora to establish a fixed dehyphenation state for production runs.
- The annotation dependencies remain optional and the existing corpus command and outputs remain unchanged.
- The models and frequency list are not redistributed.

**Constraints and behavior to preserve**

- Preserve generic folder and zip input and offer the existing plain VRT format.
- Article files are read-only. Annotation writes its output and any run state separately and does not modify the fixed starting state.
- Review the replacement dehyphenator and any remaining historical copies for licensing and attribution requirements before distribution.

**Expected validation outcomes**

- Exact-output fixtures and a comparison with the upstream tagging principles.
- A sample CWB encode and query, a full-run reconciliation, and a consistent dehyphenation report.

**Open questions and the phase that must resolve them**

| Question | Resolve before |
|---|---|
| Are the parliamentary frequency list and dehyphenation state suitable for the newspaper corpora? | Production annotation and reproducibility validation |
| Does distributing the independently drafted dehyphenator or any remaining historical copies of the previous GPLv3-influenced implementation require licensing or attribution changes? | Distribution |

## Open Questions

The decisions that remain are listed in the planning handoff.

## Final Recommendation

Build on the migrated annotation pipeline, provision and identify its resources, and validate it against `pyriksprot_tagger`. Add structured VRT and run reconciliation without replacing the existing corpus builder or generic plain-VRT workflow.
