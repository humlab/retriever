"""Turn a corpus of text files into a part-of-speech tagged VRT corpus.

Each document file is dehyphenated, split into sentences and tokens, tagged with Stanza, and written as
one VRT file, `<year>/<document_name>.vrt` under the run folder. The file is structured VRT, with a `<text>` element
holding the document's index fields and one `<s>` element per sentence, or plain VRT when the run asks for it.

The corpus is either a folder of `.txt` files or a zip holding them. Every run needs the `document_index.csv` the
corpus builder writes: its rows, in `document_id` order, decide which files are annotated.

This module holds the work; `scripts/annotate_corpus.py` is the command line in front of it.
"""

import re
import zipfile
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

import pandas as pd
from loguru import logger

from dehyphenation import SwedishDehyphenator
from tagging import Tagger
from tokenization import SegmenterRepository, Span
from vrt import InvalidTokenError, TaggedText, write_vrt

VRT_INDEX_NAME = "vrt_index.csv"
DOCUMENT_INDEX_NAME = "document_index.csv"  # written by the corpus builder; every run needs it
REQUIRED_INDEX_COLUMNS: tuple[str, ...] = ("document_id", "filename", "source", "date", "year", "media")

# Corpus metadata carried into `vrt_index.csv` and the `<text>` element of structured VRT.
METADATA_FIELDS: tuple[str, ...] = ("source", "date", "year", "media", "url")


@dataclass
class Document:
    """One document read from the corpus.

    Attributes:
        document_name (str): The document's name in the corpus, without the `.txt` extension.
        title (str): The title line of the document file.
        body (str): Everything below the blank line after the title.
        metadata (dict[str, str]): The matching row of `document_index.csv`, with empty fields dropped.
        document_id (int): The `document_id` of the index row, or -1 when the document has none.
        filename (str): The `filename` of the index row, or an empty string when the document has none.
    """

    document_name: str
    title: str
    body: str
    metadata: dict[str, str] = field(default_factory=dict)
    document_id: int = -1
    filename: str = ""

    def index_fields(self) -> dict[str, str]:
        """Return the corpus metadata the index keeps for this document.

        Returns:
            dict[str, str]: One entry per name in `METADATA_FIELDS`, empty when the index row has no value.
        """
        return {name: self.metadata.get(name, "") for name in METADATA_FIELDS}

    def text_attributes(self) -> dict[str, str]:
        """Return the `<text>` attributes of structured VRT: `id`, `title`, then the index fields.

        Returns:
            dict[str, str]: Keys in the order of `vrt.TEXT_ATTRIBUTES`; `url` is empty when the index row has none.
        """
        return {"id": self.document_name, "title": self.title, **self.index_fields()}


def _read_index_frame(handle: Any) -> pd.DataFrame:
    """Read a corpus builder index as text columns, with empty fields kept as empty strings."""
    return pd.read_csv(handle, sep=";", dtype=str, keep_default_na=False, encoding="utf-8-sig")


def _read_index_source(path: Path, document_index: str | Path | None) -> tuple[str, pd.DataFrame]:
    """Read the index file given, or the one inside the corpus; return where it came from and its rows."""
    if not path.is_dir() and not (path.is_file() and zipfile.is_zipfile(path)):
        raise ValueError(f"{path} is neither a folder nor a zip file")

    missing_hint = f"No {DOCUMENT_INDEX_NAME} in {path}; pass --document-index with the index the corpus builder wrote"
    if document_index is not None:
        if not Path(document_index).is_file():
            raise FileNotFoundError(f"Document index does not exist: {document_index}")
        return str(document_index), _read_index_frame(document_index)
    if path.is_dir():
        if not (path / DOCUMENT_INDEX_NAME).is_file():
            raise FileNotFoundError(missing_hint)
        return str(path / DOCUMENT_INDEX_NAME), _read_index_frame(path / DOCUMENT_INDEX_NAME)
    with zipfile.ZipFile(path) as archive:
        if DOCUMENT_INDEX_NAME not in archive.namelist():
            raise FileNotFoundError(missing_hint)
        with archive.open(DOCUMENT_INDEX_NAME) as handle:
            return f"{path}:{DOCUMENT_INDEX_NAME}", _read_index_frame(handle)


def load_document_index(source: str | Path, document_index: str | Path | None = None) -> pd.DataFrame:
    """Read and check the corpus builder's `document_index.csv`.

    Args:
        source (str | Path): The corpus folder or zip file.
        document_index (str | Path | None, optional): An index file kept outside the source. Defaults to None, which
            reads `document_index.csv` inside the source.

    Returns:
        pd.DataFrame: One row per document, sorted by the numeric `document_id`. Extra columns are kept.

    Raises:
        FileNotFoundError: If there is no index, or the given index file does not exist.
        ValueError: If the source is neither a folder nor a zip, a required column is missing, `document_id` is not a
            number, a `document_id` or `filename` value is repeated, or a `year` value is not four digits (it becomes
            a folder name).
    """
    location, frame = _read_index_source(Path(source), document_index)

    missing = [name for name in REQUIRED_INDEX_COLUMNS if name not in frame.columns]
    if missing:
        raise ValueError(f"{location} lacks the columns: {', '.join(missing)}")

    duplicates = frame.loc[frame["filename"].duplicated(), "filename"].unique()
    if len(duplicates):
        raise ValueError(f"{location} repeats filename values: {', '.join(map(str, duplicates[:5]))}")

    try:
        frame["document_id"] = pd.to_numeric(frame["document_id"], errors="raise").astype(int)
    except (ValueError, TypeError) as error:
        raise ValueError(f"{location} has a document_id that is not a whole number: {error}") from error

    duplicates = frame.loc[frame["document_id"].duplicated(), "document_id"].unique()
    if len(duplicates):
        raise ValueError(f"{location} repeats document_id values: {', '.join(map(str, duplicates[:5]))}")

    bad_years = frame.loc[~frame["year"].str.fullmatch(r"\d{4}"), "year"].unique()
    if len(bad_years):
        raise ValueError(f"{location} has year values that are not four digits: {', '.join(map(repr, bad_years[:5]))}")

    return frame.sort_values("document_id").reset_index(drop=True)


@contextmanager
def _open_corpus(source: Path) -> Iterator[tuple[list[str], Callable[[str], str]]]:
    """Open a corpus folder or zip for reading.

    Args:
        source (Path): A folder of `.txt` files, or a zip holding them.

    Yields:
        tuple[list[str], Callable[[str], str]]: The sorted `.txt` names and a function that returns a file's text.

    Raises:
        ValueError: If `source` is neither a folder nor a zip file.
    """
    if source.is_dir():
        names = sorted(entry.name for entry in source.iterdir() if entry.suffix == ".txt")
        yield names, lambda name: (source / name).read_text(encoding="utf-8")
    elif source.is_file() and zipfile.is_zipfile(source):
        with zipfile.ZipFile(source) as archive:
            names = sorted(name for name in archive.namelist() if name.endswith(".txt"))
            yield names, lambda name: archive.read(name).decode("utf-8")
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


@dataclass
class Skip:
    """One document that has no VRT file, or whose tokens do not match its text.

    Attributes:
        document_id (int): The `document_id` of the index row.
        filename (str): The `filename` of the index row.
        reason (str): Why the document was skipped, or what differs.
    """

    document_id: int
    filename: str
    reason: str


@dataclass
class Selection:
    """The documents chosen from the index rows, and what happened to the rows that gave none.

    Attributes:
        documents (list[Document]): Documents with a body, in `document_id` order.
        skips (list[Skip]): Rows with no article file or an empty body.
        unindexed (list[str]): Article files that no index row names.
        selected (int): The number of index rows selected.
    """

    documents: list[Document]
    skips: list[Skip]
    unindexed: list[str]
    selected: int


def select_documents(source: str | Path, index: pd.DataFrame, limit: int | None = None) -> Selection:
    """Read the article file of each selected index row.

    Args:
        source (str | Path): The corpus folder or zip.
        index (pd.DataFrame): The checked index from `load_document_index`.
        limit (int | None, optional): Select only the first N rows. Defaults to None, which selects all.

    Returns:
        Selection: The documents with a body, the skipped rows and the files without a row.

    Raises:
        ValueError: If `source` is neither a folder nor a zip file.
    """
    rows = index if limit is None else index.head(limit)
    documents: list[Document] = []
    skips: list[Skip] = []

    with _open_corpus(Path(source)) as (names, read_text):
        present = set(names)
        indexed = set(index["filename"])
        unindexed = [name for name in names if name not in indexed]
        for name in unindexed:
            logger.warning(f"unindexed file {name}: not in the document index")

        for row in rows.to_dict("records"):
            document_id, filename = int(row["document_id"]), str(row["filename"])
            reason: str | None = None
            if filename not in present:
                reason = "no article file"
            else:
                document = parse_document(filename, read_text(filename), {str(k): str(v) for k, v in row.items() if v != ""})
                document.document_id = document_id
                document.filename = filename
                if document.body:
                    documents.append(document)
                else:
                    reason = "empty body"
            if reason is not None:
                skips.append(Skip(document_id, filename, reason))
                logger.warning(f"skipped document_id={document_id} filename={filename}: {reason}")

    return Selection(documents=documents, skips=skips, unindexed=unindexed, selected=len(rows))


def tokens_match_text(text: str, sentences: list[list[Span]]) -> bool:
    """Tell whether the tokens hold every non-whitespace character of the text, in order.

    Args:
        text (str): The text that was split into sentences and tokens.
        sentences (list[list[Span]]): The tokens of each sentence.

    Returns:
        bool: True when the text and the joined tokens differ at most in whitespace.
    """
    expected = re.sub(r"\s", "", text)
    found = re.sub(r"\s", "", "".join(token for sentence in sentences for token, _, _ in sentence))
    return expected == found


class AnnotationPipeline:
    """Dehyphenate, tokenize and tag documents.

    Attributes:
        dehyphenator (SwedishDehyphenator | None): Used for each body when not None.
        tagger (Tagger): The tagger that adds lemma, POS and XPOS.
        span_differences (list[Skip]): The documents whose tokens did not match their text.
    """

    def __init__(self, tagger: Tagger, dehyphenator: SwedishDehyphenator | None = None) -> None:
        self.tagger: Tagger = tagger
        self.dehyphenator: SwedishDehyphenator | None = dehyphenator
        self.span_differences: list[Skip] = []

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

        A document whose tokens do not match its text is recorded in `span_differences` and still tagged.

        Args:
            document (Document): The document.

        Returns:
            TaggedText: The document's tagged sentences.

        Raises:
            ValueError: If a sentence cannot be tagged or written as VRT.
        """
        text = self.prepare(document)
        sentences = SegmenterRepository.sentences_of_tokens(text)
        if not tokens_match_text(text, sentences):
            reason = "token span difference"
            self.span_differences.append(Skip(document.document_id, document.filename, reason))
            logger.warning(f"{reason} document_id={document.document_id} filename={document.filename}")
        tokens_per_sentence = [[token for token, _, _ in sentence] for sentence in sentences]

        return TaggedText(sentences=self.tagger.tag_sentences(tokens_per_sentence))


@dataclass
class RunReport:
    """What happened to each selected index row.

    Attributes:
        selected (int): The number of index rows selected.
        produced (int): The number of VRT files written.
        skips (list[Skip]): Rows with no VRT file, with the reason.
        unindexed (list[str]): Article files that no index row names.
        span_differences (list[Skip]): Documents whose tokens did not match their text.
    """

    selected: int = 0
    produced: int = 0
    skips: list[Skip] = field(default_factory=list)
    unindexed: list[str] = field(default_factory=list)
    span_differences: list[Skip] = field(default_factory=list)

    def _count(self, prefix: str) -> int:
        return sum(1 for skip in self.skips if skip.reason.startswith(prefix))

    def summary(self) -> str:
        """Return the reconciliation line: selected rows as VRT files plus each kind of skip."""
        return (
            f"Reconciliation: {self.selected} rows selected = {self.produced} VRT files + {self._count('no article file')} missing + "
            f"{self._count('empty body')} empty + {self._count('rejected token')} rejected token + "
            f"{self._count('annotation failed')} failed; {len(self.unindexed)} unindexed files"
        )


def write_index(rows: list[dict[str, Any]], folder: Path) -> None:
    """Write `vrt_index.csv` for the run.

    Args:
        rows (list[dict[str, Any]]): One row per VRT file.
        folder (Path): The run folder.
    """
    pd.DataFrame(rows).to_csv(folder / VRT_INDEX_NAME, index=False, sep=";", encoding="utf-8-sig")


def annotate_corpus(  # noqa: PLR0913, PLR0917 - the run's inputs; the index is required, the rest are options
    source: str | Path,
    output_folder: str | Path,
    tagger: Tagger,
    document_index: pd.DataFrame,
    dehyphenator: SwedishDehyphenator | None = None,
    limit: int | None = None,
    plain: bool = False,
) -> tuple[pd.DataFrame, RunReport]:
    """Annotate the documents the index selects and write one VRT file per document, at `<year>/<document_name>.vrt`.

    Args:
        source (str | Path): Corpus folder or zip.
        output_folder (str | Path): Folder the VRT files and `vrt_index.csv` are written to.
        tagger (Tagger): The tagger to use.
        document_index (pd.DataFrame): The checked index from `load_document_index`.
        dehyphenator (SwedishDehyphenator | None, optional): Dehyphenates each body when given. Defaults to None.
        limit (int | None, optional): Select only the first N index rows. Defaults to None.
        plain (bool, optional): Write plain VRT, with no `<text>` or `<s>` elements. Defaults to False, which writes
            structured VRT.

    Returns:
        tuple[pd.DataFrame, RunReport]: One row per VRT file (also written as `vrt_index.csv`), and the run report.

    Raises:
        ValueError: If no document could be annotated.
        RuntimeError: If the selected rows are not all accounted for, which is a code error.
    """
    selection = select_documents(source, document_index, limit=limit)
    folder = Path(output_folder)
    folder.mkdir(parents=True, exist_ok=True)

    pipeline = AnnotationPipeline(tagger=tagger, dehyphenator=dehyphenator)
    report = RunReport(selected=selection.selected, skips=list(selection.skips), unindexed=selection.unindexed)
    rows: list[dict[str, Any]] = []

    for document in selection.documents:
        try:
            tagged = pipeline.annotate(document)
            vrt_file = f"{document.metadata['year']}/{document.document_name}.vrt"  # relative to the run folder
            write_vrt(folder / vrt_file, tagged, None if plain else document.text_attributes())
        except ValueError as error:
            reason = f"rejected token: {error}" if isinstance(error, InvalidTokenError) else f"annotation failed: {error}"
            report.skips.append(Skip(document.document_id, document.filename, reason))
            logger.error(f"skipped document_id={document.document_id} filename={document.filename}: {reason}")
            continue

        rows.append(
            {
                "document_id": document.document_id,
                "document_name": document.document_name,
                "filename": document.filename,
                "title": document.title,
                **document.index_fields(),
                "vrt_file": vrt_file,
                "num_sentences": len(tagged.sentences),
                "num_tokens": tagged.num_tokens,
                **tagger.identity,
                "dehyphen": dehyphenator is not None,
            }
        )
        logger.debug(f"wrote {vrt_file}: {tagged.num_tokens} tokens in {len(tagged.sentences)} sentences")

    report.produced = len(rows)
    report.span_differences = list(pipeline.span_differences)

    names = ", ".join(difference.filename for difference in report.span_differences)
    logger.info(f"Token span differences: {len(report.span_differences)}" + (f": {names}" if names else ""))
    logger.info(report.summary())

    if report.selected != report.produced + len(report.skips):
        raise RuntimeError(f"{report.selected} rows selected but {report.produced} files and {len(report.skips)} skips accounted for")
    if not rows:
        raise ValueError(f"No document could be annotated from {source}")

    write_index(rows, folder)

    return pd.DataFrame(rows), report
