# Retriever

Retriever is a Python command-line tool that turns Retriever text exports into a plain-text article corpus and metadata indexes. It can remove configured stop-word labels and photo credits, remove copyright footers, and report or retain duplicate articles.

The same repository holds a reusable annotation pipeline that turns any corpus of `.txt` documents into a dehyphenated, part-of-speech tagged VRT corpus.

## Requirements

- Python 3.15 or newer
- [uv](https://docs.astral.sh/uv/)

Install the dependencies:

```sh
uv sync
```

The modules are not a package. `src/` holds the library modules and `scripts/` holds the commands, so both are run from the checkout.
## Layout

| Path | Contents |
|---|---|
| `scripts/prepare_retriever_corpus.py` | Turns Retriever exports into article files and `document_index.csv` |
| `scripts/annotate_corpus.py` | The command line for the annotation pipeline |
| `src/pipeline.py` | Reads a corpus, dehyphenates, tokenizes and tags it, and writes one VRT file per document |
| `src/dehyphenation.py` | Swedish dehyphenation based on the published parliamentary corpus method |
| `src/tokenization.py` | Swedish sentence splitting and tokenization, with the models in `src/resources/` |
| `src/tagging.py` | Stanza lemma and part-of-speech tagging |
| `src/vrt.py` | Plain and structured VRT serialization |
| `src/logs.py` | The shared `-v` handling |

## Usage

Place one or more `.txt` Retriever exports in a folder, then run:

```sh
uv run python scripts/prepare_retriever_corpus.py path/to/exports
```

The export table-of-contents heading defaults to `Nyheter:`. Copyright footer removal is enabled by default; photo-credit removal is optional. Add `--help` to see the available options.

A run reports only the problems it runs into. Add `-v` for progress lines and the run summary, and `-vv` for per-article detail.

Each run writes:

- Article text files to `data/processed/<run timestamp>/`, with each file containing the article title and body.
- `document_index.csv`, `duplicates.csv`, and `run.log` to `data/logs/<run timestamp>/`.

With `--zip-output`, the article files and `document_index.csv` are written to a single `data/processed/<run timestamp>.zip` instead of a folder. The log folder is unchanged.

These paths are relative to the current working directory. CSV files are semicolon-delimited.

## Part-of-speech tagged VRT corpus

The annotation pipeline turns a text corpus into a dehyphenated, part-of-speech tagged VRT corpus. It reads one file per document and does not assume the documents are newspaper articles, so it fits other corpora with the same layout. It needs the optional dependency group, because the tagger uses Stanza and torch:

```sh
uv sync --extra annotate
uv run python scripts/annotate_corpus.py data/processed/<run timestamp> \
    --document-index data/logs/<run timestamp>/document_index.csv \
    --stanza-datadir /data/sparv/models/stanza
```

The tagger loads only local files and never contacts the Stanza server. The model folder must contain these files, and the run stops before it processes any document if one is missing:

- `lem/sv_suc_lemmatizer.pt`
- `pos/full_sv_talbanken_tagger.pt`
- `pos/full_sv_talbanken.pretrain.pt`
- `sv/pretrain/conll17.pt`
- `resources.json`

The models and `word-frequencies.pkl` are not distributed with Retriever. `models/` and `data/` are ignored by git, and no model or frequency file is committed or packaged. [docs/annotation_resources.md](docs/annotation_resources.md) records the size, checksum and origin of the files used so far, and how the tagging compares with `pyriksprot_tagger`.

The source is either a run folder or the zip `--zip-output` writes. Every run needs the corpus builder's `document_index.csv`. A zip run finds it inside the zip. A folder run has its index in `data/logs/<run timestamp>/`, so pass it with `--document-index`. The run stops before it loads the models if the index is missing, lacks one of `document_id`, `filename`, `source`, `date`, `year` or `media`, repeats a `document_id` or `filename`, or has a `year` that is not four digits. Each run writes `vrt_index.csv`, `run.log` and one file per document, `<year>/<document_name>.vrt`, to `data/vrt/<run timestamp>/`.

- Each document is dehyphenated, split into sentences, tokenized, tagged, and written as structured VRT: one token per line with the tab-separated columns `word`, `lemma`, `pos` and `xpos`, inside one `<text>` element per document and one `<s>` element per sentence. `pos` is the tag the Stanza model returns, in the SUC style (for example `NN`, `VB`, `MAD`), and `xpos` is its morphosyntactic form (for example `NN.UTR.SIN.IND.NOM`). For example:

  ```xml
  <text id="one" title="Tom &amp; Jerry" source="Kuriren" date="2019-05-01" year="2019" media="webb" url="https://example.org/1">
  <s id="one-1">
  Det	det	PN	PN.NEU.SIN.DEF.SUB+OBJ
  är	vara	VB	VB.PRS.AKT
  bra	bra	JJ	JJ.POS.UTR+NEU.SIN+PLU.IND+DEF.NOM
  .	.	MAD	MAD
  </s>
  </text>
  ```

  `<text>` carries `id` (the document name), `title` (the title line of the article file), and `source`, `date`, `year` and `media` from the index row, plus `url` when the row has one. Each sentence with tokens gets `<s id="<document name>-<n>">`, numbered from 1 in the file. In token fields and attribute values `&`, `<`, `>`, `"` and `'` are written as `&amp;`, `&lt;`, `&gt;`, `&quot;` and `&apos;`; in attribute values each run of whitespace or control characters also becomes one space.
- `--plain` writes plain VRT instead: the same token lines, unescaped, with no `<text>` or `<s>` elements, as earlier versions wrote. The files still go into the year folders.
- The index rows, in `document_id` order, decide which files are annotated, and `--limit N` takes the first N rows. A file with no row is listed in `run.log` and not annotated. A row is skipped, and logged with its `document_id` and `filename`, when its article file is missing, its body is empty, a token field is empty or holds a tab, line break or other control character (`rejected token`), or tagging fails. The other documents are still written. The run exits with an error when any row is skipped, and `run.log` holds a `Reconciliation:` line that adds the selected rows up as VRT files plus each kind of skip.
- `vrt_index.csv` has one row per VRT file: `document_id`, `document_name`, `filename`, `title`, `source`, `date`, `year`, `media`, `url`, `vrt_file` (the file's path relative to the run folder, for example `2019/one.vrt`), `num_sentences` and `num_tokens`, then the tagger (`tagger`, `stanza_datadir`, `stanza_version`) and, for the lemma, POS and pretrained models, the model path and its `sha256`, then `dehyphen` (`True` or `False`).
- Dehyphenation reads `word-frequencies.pkl` from `data/dehyphen/`, or the file given with `--word-frequencies`, and keeps its whitelist and unresolved forms there between runs. Forms not resolved by rules, the whitelist, or unequal frequencies remain unresolved for review. To make a decision, add the joined or hyphenated word, one per line, to `dehyphen_whitelist.txt.gz`.
- `--no-dehyphen` annotates the raw text.
- `--stanza-datadir` falls back to `STANZA_DATADIR`.
- `run.log` keeps these lines without `-v`: the reconciliation and skips, `Fallback tags:` (how many lemma, POS and XPOS values the tagger had to fill in), `Token span differences:` (documents whose tokens do not match their text, by name), the dehyphenation counts, and `VRT format:` (`structured` or `plain`). More steps are reported on the console and in `run.log` with `-v` and `-vv`, as for the corpus builder.

To check a run, or to load it into CWB, pipe the files of every year folder into `cwb-encode` with this attribute declaration:

```sh
cat data/vrt/<run timestamp>/*/*.vrt | cwb-encode -c utf8 -x -s -B -d <data folder> -R <registry folder>/<corpus> \
    -P lemma -P pos -P xpos -S text:0+id+title+source+date+year+media+url -S s:0+id
cwb-makeall -r <registry folder> -V <CORPUS>
```

`tests/vrt_test.py` runs this encoding on a small sample when CWB is installed, and skips otherwise.

## Development

Run the test suite with:

```sh
make test
```

The [Makefile](Makefile) also defines targets for formatting, linting, type checking, and coverage.