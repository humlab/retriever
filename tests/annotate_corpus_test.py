# ruff: noqa: PLR2004 - the tests compare with the row and token counts of small synthetic corpora
import re
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

import pipeline as annotate
from dehyphenation import SwedishDehyphenator
from tokenization import SegmenterRepository, Span
from vrt import POSITIONAL_ATTRIBUTES, Sentence, Token, to_vrt

pytest.importorskip("nltk", reason="the sentence model needs nltk")


INDEX_COLUMNS = ("document_id", "filename", "source", "date", "year", "media")


def _row(document_id: int, filename: str, **fields: str) -> dict[str, str]:
    row = {
        "document_id": str(document_id),
        "filename": filename,
        "source": "Kuriren",
        "date": "2020-12-04",
        "year": "2020",
        "media": "webb",
    }
    return {**row, **fields}


def _write_index(folder: Path, rows: list[dict[str, str]]) -> Path:
    path = folder / "document_index.csv"
    pd.DataFrame(rows).to_csv(path, sep=";", index=False, encoding="utf-8-sig")
    return path


class FakeTagger:
    """Stands in for Stanza: lower-cases the lemma so the pipeline's wiring is visible in the output."""

    folder: str = "/models/stanza"

    def __init__(self, fail_on: str | None = None, reject_on: str | None = None) -> None:
        self.fail_on = fail_on
        self.reject_on = reject_on
        self.fallbacks: Counter[str] = Counter()
        self.identity: dict[str, str] = {"tagger": "stanza", "stanza_datadir": self.folder, "stanza_version": "0.0-test"}

    def tag_sentences(self, sentences: list[list[str]]) -> list[Sentence]:
        if self.fail_on is not None and any(self.fail_on in token for sentence in sentences for token in sentence):
            raise ValueError("stanza returned 0 words for 3 tokens")
        reject = self.reject_on
        return [
            Sentence(
                tokens=[
                    Token(word=token, lemma="a\tb" if reject and reject in token else token.lower(), pos="NN", xpos="NN.UTR.SIN")
                    for token in tokens
                ]
            )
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
    _write_index(folder, [_row(0, "one.txt"), _row(1, "two.txt")])
    return folder


@pytest.fixture(name="mixed_corpus")
def fixture_mixed_corpus(tmp_path: Path) -> Path:
    folder = tmp_path / "mixed"
    folder.mkdir()
    (folder / "ok_a.txt").write_text(DOCUMENT_TWO, encoding="utf-8")
    (folder / "empty.txt").write_text("Bara en rad", encoding="utf-8")
    (folder / "broken.txt").write_text("Rubrik\n\nEtt fail stycke.\n", encoding="utf-8")
    (folder / "rejected.txt").write_text("Rubrik\n\nEtt reject stycke.\n", encoding="utf-8")
    (folder / "ok_b.txt").write_text(DOCUMENT_TWO, encoding="utf-8")
    (folder / "extra.txt").write_text(DOCUMENT_TWO, encoding="utf-8")
    names = ["ok_a.txt", "missing.txt", "empty.txt", "broken.txt", "rejected.txt", "ok_b.txt"]
    _write_index(folder, [_row(i, name) for i, name in enumerate(names, start=1)])
    return folder


def test_parse_document_splits_the_title_from_the_body() -> None:
    document = annotate.parse_document("source_one.txt", DOCUMENT_ONE)

    assert document.document_name == "source_one"
    assert document.title == "Första rubriken"
    assert document.body == "Regering-\nens beslut. Ett till."


def test_parse_document_without_a_body_keeps_an_empty_body() -> None:
    assert annotate.parse_document("one.txt", "Bara en rad").body == ""


def test_index_fields_carry_the_metadata_the_vrt_cannot() -> None:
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


def test_index_fields_are_empty_without_an_index_row() -> None:
    document = annotate.parse_document("one.txt", DOCUMENT_ONE)

    assert document.index_fields() == dict.fromkeys(annotate.METADATA_FIELDS, "")


def test_load_document_index_reads_the_index_inside_a_folder(corpus_folder: Path) -> None:
    index = annotate.load_document_index(corpus_folder)

    assert list(index.filename) == ["one.txt", "two.txt"]
    assert list(index.document_id) == [0, 1]


def test_load_document_index_reads_the_index_inside_a_zip(tmp_path: Path) -> None:
    archive = tmp_path / "corpus.zip"
    csv = _write_index(tmp_path, [_row(0, "one.txt")])
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("one.txt", DOCUMENT_ONE)
        zipped.write(csv, "document_index.csv")

    assert list(annotate.load_document_index(archive).filename) == ["one.txt"]


def test_load_document_index_reads_an_index_given_separately(corpus_folder: Path, tmp_path: Path) -> None:
    elsewhere = tmp_path / "logs"
    elsewhere.mkdir()
    path = _write_index(elsewhere, [_row(7, "two.txt")])
    (corpus_folder / "document_index.csv").unlink()

    index = annotate.load_document_index(corpus_folder, path)

    assert list(index.document_id) == [7]


def test_load_document_index_refuses_a_source_without_an_index(tmp_path: Path) -> None:
    (tmp_path / "one.txt").write_text(DOCUMENT_ONE, encoding="utf-8")

    with pytest.raises(FileNotFoundError, match="--document-index"):
        annotate.load_document_index(tmp_path)


def test_load_document_index_refuses_a_missing_index_file(corpus_folder: Path, tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="nowhere.csv"):
        annotate.load_document_index(corpus_folder, tmp_path / "nowhere.csv")


@pytest.mark.parametrize("column", INDEX_COLUMNS)
def test_load_document_index_names_a_missing_column(tmp_path: Path, column: str) -> None:
    rows = [{k: v for k, v in _row(0, "one.txt").items() if k != column}]
    _write_index(tmp_path, rows)

    with pytest.raises(ValueError, match=f"lacks the columns: {column}"):
        annotate.load_document_index(tmp_path)


def test_load_document_index_refuses_duplicate_filenames(tmp_path: Path) -> None:
    _write_index(tmp_path, [_row(0, "one.txt"), _row(1, "one.txt")])

    with pytest.raises(ValueError, match="repeats filename values: one.txt"):
        annotate.load_document_index(tmp_path)


def test_load_document_index_refuses_duplicate_document_ids(tmp_path: Path) -> None:
    _write_index(tmp_path, [_row(3, "one.txt"), _row(3, "two.txt")])

    with pytest.raises(ValueError, match="repeats document_id values: 3"):
        annotate.load_document_index(tmp_path)


def test_load_document_index_refuses_a_document_id_that_is_not_a_number(tmp_path: Path) -> None:
    _write_index(tmp_path, [{**_row(0, "one.txt"), "document_id": "abc"}])

    with pytest.raises(ValueError, match="document_id"):
        annotate.load_document_index(tmp_path)


def test_load_document_index_sorts_by_document_id_as_a_number(tmp_path: Path) -> None:
    _write_index(tmp_path, [_row(10, "a.txt"), _row(2, "b.txt"), _row(1, "c.txt")])

    assert list(annotate.load_document_index(tmp_path).document_id) == [1, 2, 10]


def test_load_document_index_refuses_something_that_is_neither_a_folder_nor_a_zip(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="neither a folder nor a zip"):
        annotate.load_document_index(tmp_path / "missing")


def test_select_documents_reads_a_folder_with_the_index_row(corpus_folder: Path) -> None:
    selection = annotate.select_documents(corpus_folder, annotate.load_document_index(corpus_folder))

    assert [d.document_name for d in selection.documents] == ["one", "two"]
    assert [d.document_id for d in selection.documents] == [0, 1]
    assert selection.documents[0].filename == "one.txt"
    assert selection.documents[0].metadata["source"] == "Kuriren"
    assert selection.selected == 2


def test_select_documents_reads_a_zip(tmp_path: Path) -> None:
    archive = tmp_path / "corpus.zip"
    csv = _write_index(tmp_path, [_row(0, "one.txt")])
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("one.txt", DOCUMENT_ONE)
        zipped.write(csv, "document_index.csv")

    selection = annotate.select_documents(archive, annotate.load_document_index(archive))

    assert [d.document_name for d in selection.documents] == ["one"]


def test_select_documents_reports_missing_empty_and_unindexed_files(mixed_corpus: Path, caplog: Any) -> None:
    selection = annotate.select_documents(mixed_corpus, annotate.load_document_index(mixed_corpus))

    assert {skip.document_id: skip.reason for skip in selection.skips} == {2: "no article file", 3: "empty body"}
    assert selection.unindexed == ["extra.txt"]
    assert "skipped document_id=2 filename=missing.txt: no article file" in caplog.text
    assert "unindexed file extra.txt" in caplog.text


def test_select_documents_stops_at_the_limit_of_rows(mixed_corpus: Path) -> None:
    selection = annotate.select_documents(mixed_corpus, annotate.load_document_index(mixed_corpus), limit=3)

    assert selection.selected == 3
    assert len(selection.documents) + len(selection.skips) == 3
    assert selection.unindexed == ["extra.txt"]


def test_pipeline_annotates_a_document_into_sentences() -> None:
    pipeline = annotate.AnnotationPipeline(tagger=FakeTagger())

    tagged = pipeline.annotate(annotate.parse_document("one.txt", DOCUMENT_ONE))

    assert [len(sentence.tokens) for sentence in tagged.sentences] == [4, 3]
    assert tagged.sentences[0].tokens[0] == Token("Regering-", "regering-", "NN", "NN.UTR.SIN")


def test_pipeline_dehyphenates_before_tokenizing(tmp_path: Path) -> None:
    dehyphenator = SwedishDehyphenator(data_folder=str(tmp_path), word_frequencies={"regeringens": 10})
    pipeline = annotate.AnnotationPipeline(tagger=FakeTagger(), dehyphenator=dehyphenator)

    tagged = pipeline.annotate(annotate.parse_document("one.txt", DOCUMENT_ONE))

    words = [token.word for sentence in tagged.sentences for token in sentence.tokens]
    assert "Regeringens" in words
    assert "Regering-" not in words
    assert dehyphenator.report.detected == 1


def _run(folder: Path, output: Path, tagger: FakeTagger | None = None, **options: Any) -> tuple[pd.DataFrame, annotate.RunReport]:
    return annotate.annotate_corpus(
        folder, output, tagger=tagger or FakeTagger(), document_index=annotate.load_document_index(folder), **options
    )


def test_annotate_corpus_writes_one_vrt_and_one_index_row_per_document(corpus_folder: Path, tmp_path: Path) -> None:
    output = tmp_path / "vrt"

    frame, report = _run(corpus_folder, output)

    assert sorted(path.name for path in output.glob("2020/*.vrt")) == ["one.vrt", "two.vrt"]
    assert list(frame.document_name) == ["one", "two"]
    assert list(frame.vrt_file) == ["2020/one.vrt", "2020/two.vrt"]
    assert list(frame.tagger) == ["stanza", "stanza"]
    assert report.selected == 2
    assert report.produced == 2

    written = (output / "2020" / "one.vrt").read_text(encoding="utf-8")
    assert "Regering-\tregering-\tNN\tNN.UTR.SIN\n" in written

    index = pd.read_csv(output / "vrt_index.csv", sep=";")
    assert list(index.columns) == [
        "document_id",
        "document_name",
        "filename",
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
        "stanza_version",
        "dehyphen",
    ]
    assert list(index.document_id) == [0, 1]
    assert list(index.dehyphen) == [False, False]


@pytest.mark.parametrize("plain", [False, True])
def test_every_token_line_has_four_non_empty_fields(corpus_folder: Path, tmp_path: Path, plain: bool) -> None:
    _run(corpus_folder, tmp_path / "vrt", plain=plain)

    lines = [
        line
        for path in (tmp_path / "vrt").glob("**/*.vrt")
        for line in path.read_text(encoding="utf-8").splitlines()
        if not line.startswith("<")
    ]

    assert lines
    assert all(len(line.split("\t")) == 4 and all(line.split("\t")) for line in lines)


def test_annotate_corpus_marks_a_dehyphenated_run(corpus_folder: Path, tmp_path: Path) -> None:
    dehyphenator = SwedishDehyphenator(data_folder=str(tmp_path / "dehyphen"), word_frequencies={"regeringens": 10})

    frame, _ = _run(corpus_folder, tmp_path / "vrt", dehyphenator=dehyphenator)

    assert list(frame.dehyphen) == [True, True]


def test_annotate_corpus_reconciles_every_selected_row(mixed_corpus: Path, tmp_path: Path, caplog: Any) -> None:
    output = tmp_path / "vrt"

    frame, report = _run(mixed_corpus, output, FakeTagger(fail_on="fail", reject_on="reject"))

    assert sorted(path.name for path in output.glob("2020/*.vrt")) == ["ok_a.vrt", "ok_b.vrt"]
    assert list(frame.filename) == ["ok_a.txt", "ok_b.txt"]
    assert report.selected == 6
    assert report.produced + len(report.skips) == report.selected
    reasons = {skip.document_id: skip.reason for skip in report.skips}
    assert reasons[2] == "no article file"
    assert reasons[3] == "empty body"
    assert reasons[4].startswith("annotation failed")
    assert reasons[5].startswith("rejected token")
    assert report.unindexed == ["extra.txt"]
    assert "skipped document_id=5 filename=rejected.txt" in caplog.text
    assert (
        "Reconciliation: 6 rows selected = 2 VRT files + 1 missing + 1 empty + 1 rejected token + 1 failed; 1 unindexed files"
        in caplog.text
    )
    assert not (output / "2020" / "rejected.vrt").exists()


def test_limit_applies_to_selected_rows(mixed_corpus: Path, tmp_path: Path) -> None:
    _, report = _run(mixed_corpus, tmp_path / "vrt", FakeTagger(fail_on="fail", reject_on="reject"), limit=3)

    assert report.selected == 3
    assert report.produced == 1
    assert len(report.skips) == 2
    assert report.unindexed == ["extra.txt"]


def test_annotate_corpus_follows_document_id_order(tmp_path: Path) -> None:
    folder = tmp_path / "ordered"
    folder.mkdir()
    (folder / "a.txt").write_text(DOCUMENT_TWO, encoding="utf-8")
    (folder / "b.txt").write_text(DOCUMENT_TWO, encoding="utf-8")
    _write_index(folder, [_row(2, "a.txt"), _row(1, "b.txt")])

    frame, _ = _run(folder, tmp_path / "vrt")

    assert list(frame.document_name) == ["b", "a"]


def test_annotate_corpus_keeps_going_when_one_document_fails(corpus_folder: Path, tmp_path: Path, caplog: Any) -> None:
    frame, report = _run(corpus_folder, tmp_path / "vrt", FakeTagger(fail_on="Regering-"))

    assert list(frame.document_name) == ["two"]
    assert [skip.filename for skip in report.skips] == ["one.txt"]
    assert "skipped document_id=0 filename=one.txt: annotation failed" in caplog.text


def test_annotate_corpus_raises_when_every_document_fails(corpus_folder: Path, tmp_path: Path, caplog: Any) -> None:
    with pytest.raises(ValueError, match="No document could be annotated"):
        _run(corpus_folder, tmp_path / "vrt", FakeTagger(fail_on=""))

    assert "Reconciliation: 2 rows selected = 0 VRT files" in caplog.text
    assert not (tmp_path / "vrt" / "vrt_index.csv").exists()


def test_tokens_match_text_ignores_whitespace_and_punctuation_splits() -> None:
    text = "Hej, du.\n\nJa."

    assert annotate.tokens_match_text(text, SegmenterRepository.sentences_of_tokens(text))


def test_tokens_match_text_finds_a_dropped_character() -> None:
    text = "Hej, du.\n\nJa."
    sentences = SegmenterRepository.sentences_of_tokens(text)
    sentences[-1] = sentences[-1][:-1]

    assert not annotate.tokens_match_text(text, sentences)


def test_annotate_corpus_names_a_document_with_a_span_difference(
    corpus_folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any
) -> None:
    real = SegmenterRepository.sentences_of_tokens

    def drop_last_token(text: str) -> list[list[Span]]:
        sentences = real(text)
        if "stycke" in text:
            sentences[-1] = sentences[-1][:-1]
        return sentences

    monkeypatch.setattr(SegmenterRepository, "sentences_of_tokens", staticmethod(drop_last_token))

    _, report = _run(corpus_folder, tmp_path / "vrt")

    assert [difference.filename for difference in report.span_differences] == ["two.txt"]
    assert "Token span differences: 1: two.txt" in caplog.text


def test_output_is_plain_verticalized_text(corpus_folder: Path, tmp_path: Path) -> None:
    frame, _ = _run(corpus_folder, tmp_path / "vrt", limit=1, plain=True)

    assert list(frame.vrt_file) == ["2020/one.vrt"]
    written = (tmp_path / "vrt" / "2020" / "one.vrt").read_text(encoding="utf-8")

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

    _run(corpus_folder, tmp_path / "vrt", limit=2, plain=True)

    assert (tmp_path / "vrt" / "2020" / "two.vrt").read_text(encoding="utf-8") == to_vrt(tagged)


def test_annotate_corpus_writes_structured_vrt_by_default(tmp_path: Path) -> None:
    folder = tmp_path / "processed"
    folder.mkdir()
    (folder / "one.txt").write_text(DOCUMENT_ONE, encoding="utf-8")
    (folder / "two.txt").write_text(DOCUMENT_TWO, encoding="utf-8")
    _write_index(folder, [_row(0, "one.txt", url="https://example.org/1"), _row(1, "two.txt", url="")])
    output = tmp_path / "vrt"

    _run(folder, output)

    assert (output / "2020" / "one.vrt").read_text(encoding="utf-8") == (
        '<text id="one" title="Första rubriken" source="Kuriren" date="2020-12-04" year="2020" media="webb"'
        ' url="https://example.org/1">\n'
        '<s id="one-1">\n'
        "Regering-\tregering-\tNN\tNN.UTR.SIN\n"
        "ens\tens\tNN\tNN.UTR.SIN\n"
        "beslut\tbeslut\tNN\tNN.UTR.SIN\n"
        ".\t.\tNN\tNN.UTR.SIN\n"
        "</s>\n"
        '<s id="one-2">\n'
        "Ett\tett\tNN\tNN.UTR.SIN\n"
        "till\ttill\tNN\tNN.UTR.SIN\n"
        ".\t.\tNN\tNN.UTR.SIN\n"
        "</s>\n"
        "</text>\n"
    )
    two = (output / "2020" / "two.vrt").read_text(encoding="utf-8")
    assert two.startswith('<text id="two" ')
    assert two.endswith("</text>\n")
    assert "url=" not in two


def test_annotate_corpus_groups_files_by_year(tmp_path: Path) -> None:
    folder = tmp_path / "processed"
    folder.mkdir()
    (folder / "one.txt").write_text(DOCUMENT_ONE, encoding="utf-8")
    (folder / "two.txt").write_text(DOCUMENT_TWO, encoding="utf-8")
    _write_index(folder, [_row(0, "one.txt", year="2019"), _row(1, "two.txt", year="2020")])
    output = tmp_path / "vrt"

    frame, _ = _run(folder, output)

    assert (output / "2019" / "one.vrt").is_file()
    assert (output / "2020" / "two.vrt").is_file()
    assert list(frame.vrt_file) == ["2019/one.vrt", "2020/two.vrt"]
    assert list(pd.read_csv(output / "vrt_index.csv", sep=";").vrt_file) == ["2019/one.vrt", "2020/two.vrt"]


def test_annotate_corpus_escapes_markup_in_structured_vrt(tmp_path: Path) -> None:
    folder = tmp_path / "processed"
    folder.mkdir()
    (folder / "one.txt").write_text('Tom & "Jerry" <x>\n\nAT&T säger <hej> "nu".\n', encoding="utf-8")
    _write_index(folder, [_row(0, "one.txt")])
    output = tmp_path / "vrt"

    _run(folder, output)

    lines = (output / "2020" / "one.vrt").read_text(encoding="utf-8").splitlines()
    assert 'title="Tom &amp; &quot;Jerry&quot; &lt;x&gt;"' in lines[0]
    token_text = "\n".join(line for line in lines if not line.startswith("<"))
    for entity in ("&amp;", "&lt;", "&gt;", "&quot;"):
        assert entity in token_text
    assert not re.search(r"&(?!amp;|lt;|gt;|quot;|apos;)", "\n".join(lines))
    assert all(line.startswith(("<text ", "<s ", "</s>", "</text>")) for line in lines if line.startswith("<"))


def test_annotate_corpus_logs_a_rejected_token_in_structured_vrt(mixed_corpus: Path, tmp_path: Path, caplog: Any) -> None:
    output = tmp_path / "vrt"

    _, report = _run(mixed_corpus, output, FakeTagger(reject_on="reject"))

    reasons = {skip.filename: skip.reason for skip in report.skips}
    assert reasons["rejected.txt"].startswith("rejected token")
    assert "skipped document_id=5 filename=rejected.txt: rejected token" in caplog.text
    assert "'reject'" in caplog.text
    assert not (output / "2020" / "rejected.vrt").exists()


@pytest.mark.parametrize("year", ["", "20", "../x"])
def test_load_document_index_refuses_a_year_that_is_not_four_digits(tmp_path: Path, year: str) -> None:
    _write_index(tmp_path, [_row(0, "one.txt", year=year)])

    with pytest.raises(ValueError, match="year values that are not four digits"):
        annotate.load_document_index(tmp_path)
