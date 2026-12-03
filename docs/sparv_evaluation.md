# Sparv Evaluation and Tooling Decision

This note records what Sparv can do, and why the VRT pipeline in this project reuses the existing Stanza and `pyriksprot` code instead of adopting Sparv. It supports [POS_TAGGED_VRT_CORPUS](proposals/POS_TAGGED_VRT_CORPUS.md).

Facts about Sparv were read from its documentation and repository on 2026-12-02. Anything not verified is marked as such.

## What Sparv is

Sparv is Språkbanken Text's command-line platform for annotating corpora. It covers the whole chain, not just tagging: import, annotate, export, and install. Its unit of work is a corpus directory:

```text
my_corpus/
├── config.yaml        # which annotations and exports are wanted
├── source/            # XML, txt, docx, odt, pdf
├── sparv-workdir/     # intermediate annotations, drives incremental re-runs
└── export/            # xml, csv, conll, cwb, stats, text
```

Annotations are declared in `config.yaml`. Sparv resolves the dependency graph between annotators, so a changed model re-runs only the affected chain. `sparv modules` lists the annotations available for the configured language, and `sparv presets` lists the bundles that Språkbanken recommends.

Status at the time of writing:

| Item | Value |
|---|---|
| License | MIT |
| Latest release | v5.3.1 |
| Development version | `5.4.0.dev0` |
| Python requirement | `>=3.11` |
| Stanza pin on `dev` | `stanza==1.10.1` |
| Other notable runtime dependencies | `torch`, `snakemake`, `protobuf`, `nltk~=3.10` |

## Available analyses for contemporary Swedish

The `SWE_DEFAULT` preset covers the analyses below. Annotations are named as they appear in `export.annotations`.

| Analysis | Annotation | Tool / model |
|---|---|---|
| Sentence segmentation | `segment.sentence` | NLTK Punkt, model trained on StorSUC |
| Tokenization | `segment.token` | Regular expressions plus a SALDO-derived word list, Swedish abbreviation handling |
| POS tagging | `stanza.pos`, `stanza.msd`, `stanza.ufeats` | Stanza; SUC MSD tags and universal features |
| SUC to UPOS mapping | `misc.upos` | Translation table; documented as "not very reliable", off by default |
| Lemmatization | `stanza.baseform` | Stanza |
| Dependency parsing | `ref`, `dephead_ref`, `deprel` | Stanza, Mamba-Dep tagset |
| Phrase structure parsing | `phrase_structure.phrase` plus name and function | Converted from the dependency parse |
| Named entity recognition | `swener.ne`, `.type`, `.subtype`, `.ex`, `.name` | HFST-SweNER; segment level; separate install |
| Sentiment analysis | `sensaldo.sentiment_label`, `.sentiment_score` | SenSALDO lexicon; per token |
| Word sense disambiguation | `wsd.sense` with likelihoods | Koala models over SALDO senses; separate install |
| Compound analysis | `saldo.complemgram`, `.compwf`, `.baseform2` | SALDO morphology, NST pronunciation lexicon, Korp frequencies |
| Lexical classes | `lexical_classes.blingbring`, `.swefn` | Blingbring and SweFN; per token and per document |
| Geotagging | `geo.geo_context` per sentence and paragraph | SweNER place names, coordinates from GeoNames |
| Readability | `readability.lix`, `.ovix`, `.nk` | Document level; LIX, OVIX, nominal ratio |
| Lexicon lookup | `saldo.baseform`, `.lemgram`, `.sense` | SALDO morphology |

Two historical branches exist. `SWE_1800` adds Hunpos adapted for 19th-century Swedish plus Dalin and Swedberg morphology and a diachronic pivot. `SWE_FSV` adds Old Swedish spelling variants and homograph sets.

For other languages Sparv offers TreeTagger, FreeLing (including NER for some languages), Stanza for English (including NER), and the Stanford Parser.

## Export and deployment

Export formats include XML (the default), CSV, CoNLL, CWB, statistics, and plain text. `sparv install` deploys a corpus and natively supports CWB data files, SQL, and Korp.

Operationally useful commands:

- `sparv run -j 4` runs annotations in parallel.
- `sparv preload` keeps annotators and models resident, aimed at many small source files.
- `sparv clean --all` clears the work directory; changing `config.yaml` requires this.
- `sparv run-rule` and `sparv create-file` run single annotators for debugging.

## What Sparv does not do

- **No document classification and no topic modelling.** There is no document categorisation, no classifier training, and no fine-tuning interface. Sentiment is a lexicon lookup per token, so article-level scores must be aggregated by the caller and will not account for negation or irony.
- **No evaluation harness.** No gold-standard scoring, no inter-annotator agreement, no accuracy reporting.
- **Swedish NER is not Stanza.** Stanza's NER is wired up for English only; Swedish uses HFST-SweNER, an external installation.
- **Several analyses are external installs.** SweNER, MaltParser, the WSD models, FreeLing, TreeTagger, the Stanford Parser, and the historical models are documented as separate setup steps rather than package extras.
- **No dehyphenation in the current analysis catalogue.** The *Available Analyses* page does not list a dehyphenation step. Whether a `dehyphen` preprocessor still exists in the code is unverified; the `dedent,dehyphen,strip` strings in the code copied into `pyriksprot` come from Sparv 4-era naming and should not be assumed current.

## File granularity

Sparv's documentation recommends source files between 1 and 10 MB and states that too many small files slow processing "due to the overhead required for each file, such as loading models". `sparv preload` is the documented remedy.

This project's corpus is 10,945 article files averaging a few kilobytes each. That is exactly the shape Sparv warns about.

## Decision: reuse existing code

The VRT pipeline stays on the existing Stanza tagger and the Swedish dehyphenator and tokenizer from `pyriksprot`, behind a local adapter. Sparv is not adopted for this deliverable.

### Reasons

**The requirement is already met by reuse.** The deliverable is VRT with `word`, `lemma`, and `pos`. Reuse produces it with an adapter plus a serializer. Sparv produces it only after adopting `config.yaml`, `sparv-workdir/`, its annotation-class model, and its export pipeline. That is a large structural cost for a feature that already exists in the codebase.

**The file granularity is the wrong shape.** Designing around a documented mismatch costs more than not having the mismatch. Splitting 10,945 small files differently, or relying on `preload` to hide per-file model loading, is work created by the choice rather than by the problem.

**`pyriksprot` is a dependency either way.** Sparv's current catalogue has no dehyphenation step, so `SwedishDehyphenator` comes from the local code regardless. Reuse therefore adds no dependency that Sparv would have avoided; Sparv only adds its own.

**Verification stays in one place.** The acceptance criterion that the concatenated `word` fields match the dehyphenated article body is a direct check when normalization, tokenization, and serialization sit in one function chain. Spread across Sparv's importer, segmenter, and exporter, the same check becomes an investigation inside someone else's work directory.

**Dependency shape.** Sparv pins `stanza==1.10.1` but also brings `torch`, `snakemake`, `protobuf`, and other machinery. Retriever's base install must stay free of `torch`, so Sparv would need an environment of its own rather than one optional extra.

### What is given up

- **Incremental re-runs.** Sparv re-annotates only what a model change invalidated. A full run here takes minutes, so this solves a problem the project does not currently have.
- **Native CWB export and `sparv install`.** `cwb-encode` over locally produced VRT is one added command.

Unverified: whether Sparv's CWB module can emit plain VRT, or only an encoded registry. This matters if Sparv is ever considered for the export step specifically.

### Changed premise

The earlier reason for bypassing Sparv was that it lagged on Stanza. That no longer holds: `dev` pins `stanza==1.10.1`, the same version installed in the `pyriksprot_tagger` environment, and requires Python `>=3.11`. A 5.4 release would be the first with a current Stanza. The decision above does not rest on the version lag; it rests on scope, file granularity, and dependency shape.

## When to revisit Sparv

Not for the VRT corpus. Two triggers would justify a new evaluation:

1. A second corpus or repeated model revisions make full re-runs painful, which is when incremental annotation starts to pay for itself.
2. Deliverable (e) enters scope — "automated extraction and tagging of references to Umeå neighborhoods in corpus (a)". SweNER plus a Umeå place-name gazetteer may be the cheapest route to named entities, and GeoNames geotagging is already built in.

The same evaluation applies to deliverables (d) and (g). SenSALDO gives a per-token sentiment signal for article-level aggregation, and GeoNames coordinates feed GIS work. Both need independent validation before they can be described as classification or as finished visualizations.

If Sparv is adopted for those, use it as an annotation service over the existing VRT rather than as a replacement for the pipeline.

## Sources

- [spraakbanken/sparv](https://github.com/spraakbanken/sparv) — repository, license, releases, `pyproject.toml` on `dev`
- [Available Analyses](https://spraakbanken.gu.se/sparv/user-manual/available-analyses/) — analysis catalogue per language
- [Command Line Interface](https://spraakbanken.gu.se/sparv/user-manual/cli/) — command reference
- [Preparing Your Corpus](https://spraakbanken.gu.se/sparv/user-manual/preparing-your-corpus/) — source file requirements and size guidance
- [Running Sparv](https://spraakbanken.gu.se/sparv/user-manual/running-sparv/) — work directory and incremental re-runs
- [Sparv Concepts](https://spraakbanken.gu.se/sparv/user-manual/concepts/) — modules, annotators, plugins
