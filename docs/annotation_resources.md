# Annotation Resources

This page records the models and word frequency list the annotation pipeline (`scripts/annotate_corpus.py`) was validated with, where they came from, and how its tagging compares with `pyriksprot_tagger`. It states what was checked on 2026-12-09 and does not describe later runs.

## Resources

The models and the frequency list are local resources. They are not tracked in git, not packaged with the corpus builder's zip output, and not redistributed. `models/` and `data/` are ignored by git.

| File (under `models/`) | Role | Size (bytes) | sha256 |
|---|---|---|---|
| `lem/sv_suc_lemmatizer.pt` | Lemma model | 8333607 | `47c2e6c719559dd54a28c8a4a6b561eede61f9ccf281c8068689a4a3a0919604` |
| `pos/full_sv_talbanken_tagger.pt` | POS model | 23261231 | `aca2c62413b2af21b66c71627ced2968be1bd0bfd2f3bb933df320deafa3ba0b` |
| `pos/full_sv_talbanken.pretrain.pt` | POS pretraining file | 156567078 | `1cce8bb90087c5bac10eda09c2cd9a9353c37eb34c8ba61884e2826caeaff66c` |
| `sv/pretrain/conll17.pt` | Swedish word vectors that Stanza loads | 107190690 | `1ef6e4170f0cc31eb1a612974eb43e7491f41a5918fadb3b2b947253e7e10e55` |
| `resources.json` | Stanza model manifest | 434061 | `3efb2833a67c0184fac2ea9986c04f9585bfb89fb943a4ab1a6bcbed641d6be0` |
| `word-frequencies.pkl` | Dehyphenation word frequencies (1,992,497 forms) | 37942310 | `daeb099e9adbc05c17bd15fe68c6d6c499a0c88d049922a83190f82d3beffec9` |

Provenance:

- The five Stanza files are copies of `/data/sparv/models/stanza` and are byte-identical to it (checked with `cmp`).
- `word-frequencies.pkl` is byte-identical to `swedeb/sample-data/data/1867-2020/v1.4.1/dehyphen/word-frequencies.pkl` in the `swedeb` repository.
- A run stops before processing when any of the five Stanza files is missing. Loading uses `download_method=None`, so it never requests files from the Stanza server. `pos/full_sv_talbanken.pretrain.pt` is checked because the upstream tagger configures it, although Stanza 1.15.1 loaded without it in a probe.

Library versions:

| | Python | Stanza | torch | Commit |
|---|---|---|---|---|
| Retriever | 3.15.2 | 1.15.1 | 2.15.0 | `540dd69` plus uncommitted changes |
| `pyriksprot_tagger` | 3.13.11 | 1.10.1 | not recorded | `pyriksprot_tagger` `5e5668d`, `pyriksprot` `006ad1a` |

Both sibling working trees had uncommitted changes when the reference files were made: `pyriksprot` (`.python-version`, `pyriksprot/sql/version`) and `pyriksprot_tagger` (`README.md`, `poetry.lock`, `pyproject.toml`, `pyriksprot_tagger/scripts/tag.py`, `pyriksprot_tagger/scripts/tag.sh`, `.python-version`). The files changed are not part of the tagging code path exercised here.

## Comparison with pyriksprot_tagger

The reference output comes from `scripts/dev/export_upstream_tags.py`, run with the `pyriksprot_tagger` environment's Python on `tests/fixtures/parity_sample.txt` (synthetic Swedish text, nine sentences, 99 tokens). The reference files are `tests/fixtures/parity_upstream_single.tsv` and `parity_upstream_sentences.tsv`. `tests/tagging_parity_test.py` repeats the comparison and runs with `STANZA_DATADIR` set to the model folder. Both tools started from an empty dehyphenation state.

| Comparison | Result |
|---|---|
| Tokens and sentence boundaries (`SegmenterRepository.sentences_of_tokens` against upstream with sentence splitting on) | Identical: the same 99 tokens and the same nine sentences. |
| Lemma, POS and XPOS when Retriever tags all 99 tokens as one sentence (upstream production path) | Identical for all 99 tokens. There is no library-version effect between Stanza 1.15.1 and 1.10.1 on this sample. |
| Lemma, POS and XPOS when Retriever tags each sentence separately | 1 of 99 tokens differs (see below). |
| Fallback tags | None used. The sample gives no token without a POS, XPOS or lemma, so Retriever's fallbacks did not change any value. |
| Dehyphenation (`parity_dehyphen_sample.txt`, `models/word-frequencies.pkl`, empty state folder) | One difference (see below). |

Differences:

1. **Per-sentence call (tagging).** Token 35, the full stop after `(se bilaga 2)`, is `MAD` when its sentence is tagged alone and `MID` when the whole text is one sentence. Upstream's production path tags the whole text as one sentence; Retriever tags each sentence. Expect this kind of difference for punctuation that ends a sentence.
2. **Fallback tags (by design).** Upstream writes the model's `upos` and `xpos` unchanged. Retriever writes `X` when the POS is missing and the POS (or `X`) when the XPOS is missing. The behavior is covered by `tests/tagging_test.py::test_tag_sentence_falls_back_when_stanza_gives_no_lemma_or_tag`. Counting fallbacks in a run is not done yet.
3. **Dehyphenation of a form with no frequency evidence.** For `xyzzy-` followed by `qwert` (neither form is in the list), upstream joins them to `xyzzyqwert`. Retriever leaves `xyzzy- qwert` unresolved and records it for review. The other cases (`skol-reformen`, `lärar- och`, `ekonomi-chef`, `bio-grafen`, `sjuk-husen`, `svart-vit`, `Nord-Sverige`) give identical text. Retriever uses the paper-based dehyphenator in `src/dehyphenation.py`; upstream uses the earlier `pyriksprot` implementation. Retriever's code is not copied from it.

The sample is small and synthetic. It shows that tokenization and the model path agree, and it does not measure the per-sentence difference on real articles.

## Tag sets

The distinct values in `tests/fixtures/parity_upstream_single.tsv` are the same values Retriever produces for the same text. The list covers this sample only and is not the complete tag set.

- `pos`: `AB`, `DT`, `HP`, `JJ`, `KN`, `MAD`, `MID`, `NN`, `PAD`, `PM`, `PN`, `PP`, `RG`, `RO`, `SN`, `VB`.
- `xpos`: `AB`, `AB.AN`, `AB.SUV`, `DT.NEU.SIN.IND`, `DT.UTR+NEU.PLU.DEF`, `DT.UTR+NEU.PLU.IND+DEF`, `DT.UTR.SIN.DEF`, `DT.UTR.SIN.IND`, `HP.-.-.-`, `JJ.POS.NEU.SIN.IND.NOM`, `JJ.POS.UTR.SIN.IND.NOM`, `JJ.SUV.UTR+NEU.SIN+PLU.DEF.NOM`, `KN`, `MAD`, `MID`, `NN.AN`, `NN.NEU.PLU.DEF.NOM`, `NN.NEU.SIN.DEF.NOM`, `NN.NEU.SIN.IND.NOM`, `NN.UTR.PLU.DEF.NOM`, `NN.UTR.PLU.IND.NOM`, `NN.UTR.SIN.DEF.NOM`, `NN.UTR.SIN.IND.NOM`, `PAD`, `PM.NOM`, `PN.NEU.SIN.DEF.SUB+OBJ`, `PN.UTR+NEU.PLU.IND.SUB+OBJ`, `PN.UTR.PLU.DEF.SUB`, `PN.UTR.SIN.DEF.SUB`, `PN.UTR.SIN.DEF.SUB+OBJ`, `PP`, `RG.NOM`, `RO.NOM`, `SN`, `VB.IMP.AKT`, `VB.INF.AKT`, `VB.PRS.AKT`, `VB.PRT.AKT`.

These are SUC-style tags, not Universal POS tags.
