"""Turn a text corpus into a part-of-speech tagged VRT corpus.

The pipeline is `raw text -> dehyphened text -> VRT`: each document file the corpus builder wrote is
dehyphenated, split into sentences and tokens, tagged with Stanza, and written as one VRT file. The
input is either a folder of `.txt` files or the zip the builder writes with `--zip-output`.
"""

import sys
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any, Iterator

import pandas as pd
import typer
from loguru import logger

# the shared modules sit next to this folder, so the script works from a checkout without an install
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from dehyphenation import SwedishDehyphenator  # noqa: E402
from logs import add_console_handler, resolve_log_level  # noqa: E402
from tagging import StanzaTagger, Tagger  # noqa: E402
from tokenization import SegmenterRepository  # noqa: E402
from vrt import TaggedText, write_vrt  # noqa: E402

VRT_FOLDER = "data/vrt"  # one subfolder per run
DEHYPHEN_FOLDER = "data/dehyphen"  # word frequencies, whitelist and unresolved forms
VRT_INDEX_NAME = "vrt_index.csv"
DOCUMENT_INDEX_NAME = "document_index.csv"  # written by the corpus builder, read as the source of metadata

# Corpus metadata carried into `vrt_index.csv`, since the VRT files hold no document attributes.
METADATA_FIELDS: tuple[str, ...] = ("source", "date", "year", "media", "url")


@dataclass
class Document:
    """One document read from the corpus.

    Attributes:
        document_name (str): The document's name in the corpus, without the `.txt` extension.
        title (str): The title line of the document file.
        body (str): Everything below the blank line after the title.
        metadata (dict[str, str]): The matching row of `document_index.csv`, when the corpus has one.
    """

    document_name: str
    title: str
    body: str
    metadata: dict[str, str] = field(default_factory=dict)

    def index_fields(self) -> dict[str, str]:
        """Return the corpus metadata the index keeps for this document.

        Returns:
            dict[str, str]: One entry per name in `METADATA_FIELDS`, empty when the corpus does not have it.
        """
        return {name: self.metadata.get(name, "") for name in METADATA_FIELDS}


def _read_index(source: Path) -> dict[str, dict[str, str]]:
    """Read `document_index.csv` from the corpus, when present.

    Args:
        source (Path): The corpus folder or zip file.

    Returns:
        dict[str, dict[str, str]]: Rows keyed by filename, with empty fields dropped.
    """
    if source.is_dir():
        filename = source / DOCUMENT_INDEX_NAME
        if not filename.is_file():
            logger.info(f"No {DOCUMENT_INDEX_NAME} in {source}; the documents carry only their title")
            return {}
        frame = pd.read_csv(filename, sep=";", dtype=str, keep_default_na=False)
    elif source.is_file() and zipfile.is_zipfile(source):
        with zipfile.ZipFile(source) as archive:
            if DOCUMENT_INDEX_NAME not in archive.namelist():
                logger.info(f"No {DOCUMENT_INDEX_NAME} in {source.name}; the documents carry only their title")
                return {}
            with archive.open(DOCUMENT_INDEX_NAME) as handle:
                frame = pd.read_csv(handle, sep=";", dtype=str, keep_default_na=False, encoding="utf-8-sig")
    else:
        return {}  # the caller reports the source that is neither a folder nor a zip

    return {str(row["filename"]): {str(k): v for k, v in row.items() if v and k != "filename"} for row in frame.to_dict("records")}


def _iter_document_files(source: Path) -> Iterator[tuple[str, str]]:
    """Yield `(filename, text)` for every document in the corpus, in name order.

    Args:
        source (Path): A folder of `.txt` files, or a zip holding them.

    Yields:
        tuple[str, str]: The file name and its text.
    """
    if source.is_dir():
        for filename in sorted(source.iterdir()):
            if filename.suffix == ".txt":
                yield filename.name, filename.read_text(encoding="utf-8")
    elif source.is_file() and zipfile.is_zipfile(source):
        with zipfile.ZipFile(source) as archive:
            for name in sorted(archive.namelist()):
                if name.endswith(".txt"):
                    yield name, archive.read(name).decode("utf-8")
    else:
        raise ValueError(f"{source} is neither a folder nor a zip file")


def parse_document(filename: str, text: str, metadata: dict[str, str] | None = None) -> Document:
    """Split a document file into its title and its body.

    Args:
        filename (str): The file name the text was read from.
        text (str): The file text, as the corpus builder writes it: title, a blank line, then the body.
        metadata (dict[str, str] | None, optional): The row from `document_index.csv`. Defaults to None.

    Returns:
        Document: The document, with the file's stem as its document name.
    """
    title, _, body = text.partition("\n\n")
    return Document(
        document_name=Path(filename).stem,
        title=title.strip(),
        body=body.strip(),
        metadata=metadata or {},
    )


def read_documents(source: str | Path, limit: int | None = None) -> list[Document]:
    """Read the documents of a corpus folder or zip.

    Args:
        source (str | Path): The corpus to read.
        limit (int | None, optional): Stop after this many documents. Defaults to None, which reads all.

    Returns:
        list[Document]: The documents, in file name order.

    Raises:
        ValueError: If `source` is neither a folder nor a zip file, or holds no documents.
    """
    path = Path(source)
    index = _read_index(path)

    documents: list[Document] = []
    for filename, text in _iter_document_files(path):
        if limit is not None and len(documents) >= limit:
            break
        document = parse_document(filename, text, index.get(filename))
        if not document.body:
            logger.warning(f"No body in {filename}; skipped")
            continue
        documents.append(document)

    if not documents:
        raise ValueError(f"No documents with a body in {source}")

    return documents


class AnnotationPipeline:
    """Dehyphenate, tokenize and tag documents.

    Attributes:
        dehyphenator (SwedishDehyphenator | None): Used for each body when not None.
        tagger (StanzaTagger): The tagger that adds lemma, POS and XPOS.
    """

    def __init__(self, tagger: Tagger, dehyphenator: SwedishDehyphenator | None = None) -> None:
        self.tagger: Tagger = tagger
        self.dehyphenator: SwedishDehyphenator | None = dehyphenator

    def prepare(self, document: Document) -> str:
        """Run the text half of the pipeline for one document.

        Args:
            document (Document): The document.

        Returns:
            str: The body after dehyphenation, or unchanged when no dehyphenator is set.
        """
        return self.dehyphenator.dehyphen_text(document.body) if self.dehyphenator else document.body

    def annotate(self, document: Document) -> TaggedText:
        """Turn one document into a tagged text ready for VRT.

        Args:
            document (Document): The document.

        Returns:
            TaggedText: The document's tagged sentences.

        Raises:
            ValueError: If a sentence cannot be tagged or written as VRT.
        """
        text = self.prepare(document)
        sentences = SegmenterRepository.sentences_of_tokens(text)
        tokens_per_sentence = [[token for token, _, _ in sentence] for sentence in sentences]

        return TaggedText(sentences=self.tagger.tag_sentences(tokens_per_sentence))


def write_index(rows: list[dict[str, Any]], folder: Path) -> None:
    """Write `vrt_index.csv` for the run.

    Args:
        rows (list[dict[str, Any]]): One row per VRT file.
        folder (Path): The run folder.
    """
    pd.DataFrame(rows).to_csv(folder / VRT_INDEX_NAME, index=False, sep=";", encoding="utf-8-sig")


def annotate_corpus(
    source: str | Path,
    output_folder: str | Path,
    tagger: Tagger,
    dehyphenator: SwedishDehyphenator | None = None,
    limit: int | None = None,
) -> pd.DataFrame:
    """Annotate every document in `source` and write one VRT file per document.

    Args:
        source (str | Path): Corpus folder or zip.
        output_folder (str | Path): Folder the VRT files and `vrt_index.csv` are written to.
        tagger (StanzaTagger): The tagger to use.
        dehyphenator (SwedishDehyphenator | None, optional): Dehyphenates each body when given. Defaults to None.
        limit (int | None, optional): Stop after this many documents. Defaults to None.

    Returns:
        pd.DataFrame: One row per VRT file, also written as `vrt_index.csv`.

    Raises:
        ValueError: If no document could be annotated.
    """
    documents = read_documents(source, limit=limit)
    folder = Path(output_folder)
    folder.mkdir(parents=True, exist_ok=True)

    pipeline = AnnotationPipeline(tagger=tagger, dehyphenator=dehyphenator)
    rows: list[dict[str, Any]] = []
    failed = 0

    for document in documents:
        try:
            tagged = pipeline.annotate(document)
            vrt_file = f"{document.document_name}.vrt"
            write_vrt(folder / vrt_file, tagged)
        except ValueError as error:
            failed += 1
            logger.error(f"FAILED: {document.document_name}: {error}")
            continue

        rows.append(
            {
                "document_name": document.document_name,
                "title": document.title,
                **document.index_fields(),
                "vrt_file": vrt_file,
                "num_sentences": len(tagged.sentences),
                "num_tokens": tagged.num_tokens,
                "tagger": "stanza",
                "stanza_datadir": tagger.folder,
            }
        )
        logger.debug(f"wrote {vrt_file}: {tagged.num_tokens} tokens in {len(tagged.sentences)} sentences")

    if not rows:
        raise ValueError(f"No document could be annotated from {source}")

    frame = pd.DataFrame(rows)
    write_index(rows, folder)

    if failed:
        logger.warning(f"{failed} of {len(documents)} documents failed; see the errors above")

    return frame


def main(  # noqa: PLR0913, PLR0917 - these are the options of the command line, not parameters to split up
    source: str,
    output_folder: str = VRT_FOLDER,
    stanza_datadir: str | None = None,
    dehyphen_folder: str = DEHYPHEN_FOLDER,
    word_frequencies: str | None = None,
    dehyphen: bool = True,
    limit: int | None = None,
    verbose: Annotated[int, typer.Option("-v", "--verbose", count=True, help="Say more: -v for progress, -vv for detail.")] = 0,
) -> None:
    """Annotate a corpus folder or zip and write one VRT file per document.

    Args:
        source (str): Folder of `.txt` documents, or the zip the corpus builder writes with `--zip-output`.
        output_folder (str, optional): Where to write the run. Defaults to `data/vrt`.
        stanza_datadir (str | None, optional): Stanza model folder. Falls back to `STANZA_DATADIR`.
        dehyphen_folder (str, optional): Folder with the word frequencies and the whitelist. Defaults to
            `data/dehyphen`.
        word_frequencies (str | None, optional): Word frequency file. Defaults to `word-frequencies.pkl` in
            `dehyphen_folder`.
        dehyphen (bool, optional): Dehyphenate each body before tokenizing. Pass `--no-dehyphen` to annotate the
            raw text. Defaults to True.
        limit (int | None, optional): Annotate only the first N documents. Defaults to None.
        verbose (int, optional): How many -v flags were given. Defaults to 0.
    """
    level: str = resolve_log_level(verbose)
    run: str = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    run_folder = Path(output_folder) / run

    console_id: int = add_console_handler(level)
    handler_id: int = logger.add(run_folder / "run.log", level=level, encoding="utf8", mode="w")
    try:
        dehyphenator: SwedishDehyphenator | None = None
        if dehyphen:
            Path(dehyphen_folder).mkdir(parents=True, exist_ok=True)
            dehyphenator = SwedishDehyphenator(data_folder=dehyphen_folder, word_frequencies=word_frequencies)

        tagger = StanzaTagger(stanza_datadir=stanza_datadir)
        frame = annotate_corpus(source, run_folder, tagger, dehyphenator=dehyphenator, limit=limit)

        if dehyphenator is not None:
            dehyphenator.flush()
            logger.info(f"dehyphen: {dehyphenator.report}")

        logger.info(f"Run summary: {len(frame)} documents, {int(frame.num_tokens.sum())} tokens written to {run_folder}")
    finally:
        logger.remove(handler_id)
        logger.remove(console_id)


def cli() -> None:
    """Command line entry point, see main() for the arguments."""
    typer.run(main)


if __name__ == "__main__":  # pragma: no cover
    cli()
