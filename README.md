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
| `src/vrt.py` | Plain VRT serialization |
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
uv run python scripts/annotate_corpus.py data/processed/<run timestamp> --stanza-datadir /data/sparv/models/stanza
```

The source is either a run folder or the zip `--zip-output` writes. Each run writes one `.vrt` file per document, `vrt_index.csv`, and `run.log` to `data/vrt/<run timestamp>/`.

- Each document is dehyphenated, split into sentences, tokenized, tagged, and written as plain VRT: one token per line with the tab-separated columns `word`, `lemma`, `pos` and `xpos`. The files carry no structural elements and no document attributes, so a document's metadata lives in `document_index.csv` and `vrt_index.csv`.
- `vrt_index.csv` also repeats the documents' `source`, `date`, `year`, `media` and `url`, so a VRT file can be tied back to its metadata without reading the corpus index.
- Dehyphenation reads `word-frequencies.pkl` from `data/dehyphen/`, or the file given with `--word-frequencies`, and keeps its whitelist and unresolved forms there between runs. Forms not resolved by rules, the whitelist, or unequal frequencies remain unresolved for review. To make a decision, add the joined or hyphenated word, one per line, to `dehyphen_whitelist.txt.gz`.
- `--no-dehyphen` annotates the raw text.
- `--stanza-datadir` falls back to `STANZA_DATADIR`.
- Steps of the run are reported with `-v` and `-vv`, as for the corpus builder.

## Development

Run the test suite with:

```sh
make test
```

The [Makefile](Makefile) also defines targets for formatting, linting, type checking, and coverage.