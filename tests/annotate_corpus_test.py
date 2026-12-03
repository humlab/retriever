import zipfile
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

import annotate_corpus as annotate
from dehyphenation import SwedishDehyphenator
from vrt import POSITIONAL_ATTRIBUTES, Sentence, Token, to_vrt

pytest.importorskip("nltk", reason="the sentence model needs nltk")


class FakeTagger:
    """Stands in for Stanza: upper-cases the lemma so the pipeline's wiring is visible in the output."""

    folder: str = "/models/stanza"

    def __init__(self, fail_on: str | None = None) -> None:
        self.fail_on = fail_on

    def tag_sentences(self, sentences: list[list[str]]) -> list[Sentence]:
        if self.fail_on is not None and any(self.fail_on in token for sentence in sentences for token in sentence):
            raise ValueError("stanza returned 0 words for 3 tokens")
        return [
            Sentence(tokens=[Token(word=token, lemma=token.lower(), pos="NN", xpos="NN.UTR.SIN") for token in tokens])
            for tokens in sentences
        ]


DOCUMENT_ONE = "Första rubriken\n\nRegering-\nens beslut. Ett till.\n"
DOCUMENT_TWO = "Andra rubriken\n\nEtt stycke.\n"


@pytest.fixture(name="corpus_folder")
def fixture_corpus_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "processed"
    folder.mkdir()
    (folder / "one.txt").write_text(DOCUMENT_ONE, encoding="utf-8")
    (folder / "two.txt").write_text(DOCUMENT_TWO, encoding="utf-8")
    return folder


def test_parse_document_splits_the_title_from_the_body() -> None:
    document = annotate.parse_document("source_one.txt", DOCUMENT_ONE)

    assert document.document_name == "source_one"
    assert document.title == "Första rubriken"
    assert document.body == "Regering-\nens beslut. Ett till."


def test_parse_document_without_a_body_keeps_an_empty_body() -> None:
    assert annotate.parse_document("one.txt", "Bara en rad").body == ""


def test_index_fields_carry_the_metadata_the_vrt_cannot(corpus_folder: Path) -> None:
    document = annotate.parse_document(
        "one.txt",
        DOCUMENT_ONE,
        {"source": "Västerbottens-Kuriren", "date": "2020-12-04", "year": "2020", "media": "print", "url": ""},
    )

    assert document.index_fields() == {
        "source": "Västerbottens-Kuriren",
        "date": "2020-12-04",
        "year": "2020",
        "media": "print",
        "url": "",
    }


def test_index_fields_are_empty_without_an_index_row(corpus_folder: Path) -> None:
    document = annotate.parse_document("one.txt", DOCUMENT_ONE)

    assert document.index_fields() == dict.fromkeys(annotate.METADATA_FIELDS, "")


def test_read_documents_reads_a_folder(corpus_folder: Path) -> None:
    documents = annotate.read_documents(corpus_folder)

    assert [a.document_name for a in documents] == ["one", "two"]


def test_read_documents_takes_the_index_of_a_folder_run(corpus_folder: Path) -> None:
    pd.DataFrame([{"filename": "one.txt", "source": "Kuriren", "date": "2020-12-04", "year": "2020", "media": "webb", "url": ""}]).to_csv(
        corpus_folder / "document_index.csv", sep=";", index=False, encoding="utf-8-sig"
    )

    documents = annotate.read_documents(corpus_folder)

    assert documents[0].metadata["source"] == "Kuriren"
    assert documents[1].metadata == {}


def test_read_documents_reads_a_zip_and_its_index(tmp_path: Path) -> None:
    archive = tmp_path / "corpus.zip"
    index = "filename;source;year;media\none.txt;Kuriren;2020;print\n"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("one.txt", DOCUMENT_ONE)
        zipped.writestr("document_index.csv", index.encode("utf-8-sig"))

    documents = annotate.read_documents(archive)

    assert [a.document_name for a in documents] == ["one"]
    assert documents[0].metadata == {"source": "Kuriren", "year": "2020", "media": "print"}


def test_read_documents_skips_a_document_without_a_body(corpus_folder: Path, caplog: Any) -> None:
    (corpus_folder / "three.txt").write_text("Bara en rad", encoding="utf-8")

    documents = annotate.read_documents(corpus_folder)

    assert [a.document_name for a in documents] == ["one", "two"]
    assert "No body in three.txt; skipped" in caplog.text


def test_read_documents_stops_at_the_limit(corpus_folder: Path) -> None:
    assert [a.document_name for a in annotate.read_documents(corpus_folder, limit=1)] == ["one"]


def test_read_documents_refuses_a_source_with_no_documents(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()

    with pytest.raises(ValueError, match="No documents with a body"):
        annotate.read_documents(empty)


def test_read_documents_refuses_something_that_is_neither_a_folder_nor_a_zip(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="neither a folder nor a zip"):
        annotate.read_documents(tmp_path / "missing")


def test_pipeline_annotates_a_document_into_sentences() -> None:
    pipeline = annotate.AnnotationPipeline(tagger=FakeTagger())

    tagged = pipeline.annotate(annotate.parse_document("one.txt", DOCUMENT_ONE))

    assert [len(sentence.tokens) for sentence in tagged.sentences] == [4, 3]
    assert tagged.sentences[0].tokens[0] == Token("Regering-", "regering-", "NN", "NN.UTR.SIN")


def test_pipeline_dehyphenates_before_tokenizing(tmp_path: Path) -> None:
    dehyphenator = SwedishDehyphenator(data_folder=str(tmp_path), word_frequencies={"regeringen": 10})
    pipeline = annotate.AnnotationPipeline(tagger=FakeTagger(), dehyphenator=dehyphenator)

    tagged = pipeline.annotate(annotate.parse_document("one.txt", DOCUMENT_ONE))

    words = [token.word for sentence in tagged.sentences for token in sentence.tokens]
    assert "Regeringens" in words
    assert "Regering-" not in words
    assert dehyphenator.report.detected == 1


def test_annotate_corpus_writes_one_vrt_and_one_index_row_per_document(corpus_folder: Path, tmp_path: Path) -> None:
    output = tmp_path / "vrt"

    frame = annotate.annotate_corpus(corpus_folder, output, tagger=FakeTagger())

    assert sorted(path.name for path in output.glob("*.vrt")) == ["one.vrt", "two.vrt"]
    assert list(frame.document_name) == ["one", "two"]
    assert list(frame.vrt_file) == ["one.vrt", "two.vrt"]
    assert list(frame.tagger) == ["stanza", "stanza"]
    assert list(frame.stanza_datadir) == ["/models/stanza", "/models/stanza"]

    written = (output / "one.vrt").read_text(encoding="utf-8")
    assert written.startswith("Regering-\tregering-\tNN\tNN.UTR.SIN\n")
    assert "<" not in written  # plain verticalized text, with no structural elements

    index = pd.read_csv(output / "vrt_index.csv", sep=";")
    assert list(index.columns) == [
        "document_name",
        "title",
        "source",
        "date",
        "year",
        "media",
        "url",
        "vrt_file",
        "num_sentences",
        "num_tokens",
        "tagger",
        "stanza_datadir",
    ]


def test_annotate_corpus_keeps_going_when_one_document_fails(corpus_folder: Path, tmp_path: Path, caplog: Any) -> None:
    frame = annotate.annotate_corpus(corpus_folder, tmp_path / "vrt", tagger=FakeTagger(fail_on="Regering-"))

    assert list(frame.document_name) == ["two"]
    assert "FAILED: one" in caplog.text
    assert "1 of 2 documents failed" in caplog.text


def test_annotate_corpus_raises_when_every_document_fails(corpus_folder: Path, tmp_path: Path) -> None:
    every_document = FakeTagger(fail_on="")

    with pytest.raises(ValueError, match="No document could be annotated"):
        annotate.annotate_corpus(corpus_folder, tmp_path / "vrt", tagger=every_document)


def test_output_is_plain_verticalized_text(corpus_folder: Path, tmp_path: Path) -> None:
    annotate.annotate_corpus(corpus_folder, tmp_path / "vrt", tagger=FakeTagger(), limit=1)

    written = (tmp_path / "vrt" / "one.vrt").read_text(encoding="utf-8")

    assert written == (
        "Regering-\tregering-\tNN\tNN.UTR.SIN\n"
        "ens\tens\tNN\tNN.UTR.SIN\n"
        "beslut\tbeslut\tNN\tNN.UTR.SIN\n"
        ".\t.\tNN\tNN.UTR.SIN\n"
        "Ett\tett\tNN\tNN.UTR.SIN\n"
        "till\ttill\tNN\tNN.UTR.SIN\n"
        ".\t.\tNN\tNN.UTR.SIN\n"
    )
    # the sentence ends are gone, so every line has the same four fields
    assert {len(line.split("\t")) for line in written.splitlines()} == {len(POSITIONAL_ATTRIBUTES)}


def test_to_vrt_of_a_tagged_document_matches_what_was_written(corpus_folder: Path, tmp_path: Path) -> None:
    pipeline = annotate.AnnotationPipeline(tagger=FakeTagger())
    tagged = pipeline.annotate(annotate.parse_document("two.txt", DOCUMENT_TWO))

    annotate.annotate_corpus(corpus_folder, tmp_path / "vrt", tagger=FakeTagger(), limit=2)

    assert (tmp_path / "vrt" / "two.vrt").read_text(encoding="utf-8") == to_vrt(tagged)
