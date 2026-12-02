import os
import zipfile
from pathlib import Path
from typing import Any, LiteralString

import pandas as pd
import pytest
import typer
from loguru import logger
from pandas import Timestamp

import retriever.create_corpus


@pytest.fixture(name="input_file")
def fixture_input_file(tmp_path: Path) -> Path:
    file = tmp_path / "input.txt"
    content = """Some text
Datum 2024-01-30

Innehållsförteckning:

> Title One, Source One, 2020-12-04 05:26

> Title Two, Source Two, 2023-12-04 04:32


Title One
Source One, 2020-12-04 05:26
Publicerat på webb.

Text one.
==============================================================================

Title Two
Source Two, 2020-12-04 04:32
Publicerat i print.

Text two.

"""

    file.write_text(content)
    return file


@pytest.fixture(name="expected_corpus")
def fixture_corpus() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "title": {0: "Title One", 1: "Title Two"},
            "source": {0: "Source One", 1: "Source Two"},
            "date": {0: "2020-12-04 05:26", 1: "2023-12-04 04:32"},
            "toc_line_number": {0: 6, 1: 8},
            "full_text": {
                0: "Title One\nSource One, 2020-12-04 05:26\nPublicerat på webb.\n\nText one.",
                1: "Title Two\nSource Two, 2020-12-04 04:32\nPublicerat i print.\n\nText two.",
            },
            "header": {
                0: "Title One\nSource One, 2020-12-04 05:26\nPublicerat på webb.",
                1: "Title Two\nSource Two, 2020-12-04 04:32\nPublicerat i print.",
            },
            "media": {0: "webb", 1: "print"},
            "pages": {0: None, 1: None},
            "url": {0: None, 1: None},
            "article_text": {0: "Text one.", 1: "Text two."},
            "credits": {0: 0, 1: 0},
            "credits_left": {0: 0, 1: 0},
            "date_time": {0: Timestamp("2020-12-04 05:26:00"), 1: Timestamp("2023-12-04 04:32:00")},
        }
    )


def test_get_toc(input_file: Any) -> None:
    toc, offset = retriever.create_corpus.get_toc(input_file, "Innehållsförteckning:")

    expected_toc: list[list[str | int]] = [
        ["Title One", "Source One", "2020-12-04 05:26", 6],
        ["Title Two", "Source Two", "2023-12-04 04:32", 8],
    ]
    expected_offset = 9  # the line below the last toc entry (line 8); the blank lines in between are stripped away

    assert toc == expected_toc
    assert offset == expected_offset


def test_get_articles(input_file: Any) -> None:
    _, offset = retriever.create_corpus.get_toc(input_file, "Innehållsförteckning:")
    articles = retriever.create_corpus.get_articles(input_file, offset)

    expected_articles = [
        "Title One\nSource One, 2020-12-04 05:26\nPublicerat på webb.\n\nText one.",
        "Title Two\nSource Two, 2020-12-04 04:32\nPublicerat i print.\n\nText two.",
    ]

    assert articles == expected_articles


def test_create_corpus(input_file: Any, expected_corpus: pd.DataFrame) -> None:
    toc, offset = retriever.create_corpus.get_toc(input_file, "Innehållsförteckning:")
    articles = retriever.create_corpus.get_articles(input_file, offset)
    corpus = retriever.create_corpus.create_corpus(toc, articles)

    assert corpus.equals(expected_corpus)


def test_create_corpus_without_body_has_empty_article_text() -> None:
    toc: list[list[Any]] = [["Title", "Source", "2020-12-04 05:26", 6]]
    article = "Title\nSource, 2020-12-04 05:26\nPublicerat på webb."

    corpus = retriever.create_corpus.create_corpus(toc, [article])

    assert corpus["article_text"].tolist() == [""]


def test_create_corpus_raises_when_toc_and_articles_differ() -> None:
    toc: list[list[Any]] = [["Title", "Source", "2020-12-04 05:26", 6]]

    with pytest.raises(ValueError, match="1 table of contents entries but 2 articles"):
        retriever.create_corpus.create_corpus(toc, ["article one", "article two"])


def test_save_archive_holds_the_articles_and_the_document_index(tmp_path: Path) -> None:
    document_index = pd.DataFrame(
        {
            "filename": ["article_one.txt", "article_two.txt"],
            "title": ["Article One", "Article Two"],
            "article_text": ["Text one.", "Text two."],
            "document_id": [0, 1],
        }
    )
    archive_file = tmp_path / "corpus.zip"

    saved = retriever.create_corpus.save_archive(document_index, document_index.drop(columns=["article_text"]), str(archive_file))

    assert saved == len(document_index)
    with zipfile.ZipFile(archive_file) as archive:
        assert sorted(archive.namelist()) == ["article_one.txt", "article_two.txt", "document_index.csv"]
        assert archive.read("article_one.txt").decode("utf-8") == "Article One\n\nText one."
        index_lines = archive.read("document_index.csv").decode("utf-8-sig").splitlines()
    assert index_lines[0] == "filename;title;document_id"
    assert index_lines[1] == "article_one.txt;Article One;0"


def test_main_writes_one_archive_instead_of_a_folder(input_file: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    processed_folder = tmp_path / "processed"
    logs_folder = tmp_path / "logs"
    monkeypatch.setattr(retriever.create_corpus, "PROCESSED_FOLDER", str(processed_folder))
    monkeypatch.setattr(retriever.create_corpus, "LOGS_FOLDER", str(logs_folder))

    retriever.create_corpus.main(str(input_file.parent), toc_name="Innehållsförteckning:", zip_output=True)

    archives = list(processed_folder.glob("*.zip"))
    assert len(archives) == 1
    assert len(list(processed_folder.iterdir())) == 1  # no run folder next to the archive

    with zipfile.ZipFile(archives[0]) as archive:
        names = archive.namelist()
    assert "document_index.csv" in names
    assert sorted(name for name in names if name.endswith(".txt")) == [
        "source_one_title_one_202012040526_webb.txt",
        "source_two_title_two_202312040432_print.txt",
    ]
    assert len(list(logs_folder.glob("*/document_index.csv"))) == 1


def test_create_corpus_keeps_row_with_unparsable_date() -> None:
    toc: list[list[Any]] = [["Title", "Source", "okänt datum", 6]]
    article = "Title\nSource, okänt datum\nPublicerat på webb.\n\nBody."

    corpus = retriever.create_corpus.create_corpus(toc, [article])

    assert corpus["date_time"].isna().all()


def test_create_corpus_applies_stop_words_and_caption_removal(caplog: Any) -> None:
    toc: list[list[Any]] = [["Title", "Source One", "2020-12-04 05:26", 6]]
    article = (
        "Title\nSource One, 2020-12-04 05:26\nPublicerat på webb.\n\n"
        "Ledare: En åsikt.\n\nBild: Namn Namnsson/TT\n\nBrödtext.\nLäs hela artikeln på https://a.se"
    )

    corpus = retriever.create_corpus.create_corpus(toc, [article], stop_words="Ledare|Krönika", remove_captions=True)
    text: str = corpus["article_text"][0]

    assert text.startswith("En åsikt.")
    assert text.endswith("Brödtext.")
    assert "Ledare:" not in text
    assert "Bild:" not in text
    assert corpus["url"][0] == "https://a.se"
    # the caller is told once per export that captions are only cut where the export ends them
    assert "Missing values in df" not in caplog.text


def test_get_toc_warns_about_unparsed_line(tmp_path: Path, caplog: Any) -> None:
    file = tmp_path / "input.txt"
    file.write_text("Innehållsförteckning:\n\n> A Title, A Source, 2020-12-04 05:26\n> B Title, B Source\n\nend\n")

    toc, _ = retriever.create_corpus.get_toc(str(file), "Innehållsförteckning:")

    assert [entry[0] for entry in toc] == ["A Title"]
    assert "WARNING" in caplog.text
    assert "Unparsed toc line 4: '> B Title, B Source'" in caplog.text


def test_main_names_the_file_that_has_no_table_of_contents(tmp_path: Path) -> None:
    (tmp_path / "dumm.txt").write_text("Någon text som inte är ett export.\n", encoding="utf-8")

    with pytest.raises(ValueError, match="dumm.txt"):
        retriever.create_corpus.main(str(tmp_path))


def test_main_names_the_folder_that_has_no_exports(tmp_path: Path) -> None:
    (tmp_path / "läs_mig.md").write_text("Mappen innehåller inga export.\n", encoding="utf-8")

    with pytest.raises(ValueError, match="No .txt exports in"):
        retriever.create_corpus.main(str(tmp_path))


@pytest.fixture(name="duplicates")
def fixture_duplicates() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "title": {0: "Title", 1: "Title"},
            "source": {0: "Source", 1: "Source"},
            "date": {0: "2020-12-04", 1: "2020-12-04"},
            "toc_line_number": {0: 6, 1: 8},
            "full_text": {
                0: "Title\nSource, 2020-12-04 05:26\nPublicerat på webb.\n\nText.",
                1: "Title\nSource, 2020-12-04 05:26\nPublicerat på webb.\n\nDifferent text.",
            },
            "header": {
                0: "Title\nSource, 2020-12-04 05:26\nPublicerat på webb.",
                1: "Title\nSource, 2020-12-04 05:26\nPublicerat på webb.",
            },
            "media": {0: "webb", 1: "webb"},
            "pages": {0: None, 1: None},
            "url": {0: None, 1: None},
            "article_text": {0: "Text.", 1: "nDifferent text."},
            "date_time": {0: Timestamp("2020-12-04 05:26:00"), 1: Timestamp("2020-12-04 05:26:00")},
            "document_name": {0: "Document_20201204_webb", 1: "Document_20201204_webb"},
            "filename": {0: "Document_20201204_webb.txt", 1: "Document_20201204_webb.txt"},
            "year": {0: "2020", 1: "2020"},
            "input_file": {0: "input.txt", 1: "input.txt"},
            "id": {0: "001001", 1: "001002"},
            "document_id": {0: "001", 1: "002"},
        }
    )


def test_log_diffs(caplog: Any, duplicates: pd.DataFrame) -> None:
    retriever.create_corpus.log_diffs(duplicates)

    assert caplog.text

    expected_output = "Differences for ('Document_20201204_webb', 'Source', '2020-12-04', 'webb'):\n- Text.\n+ nDifferent text."

    # the diff bodies are detail, so the default level is one run.log does not keep
    assert "DEBUG" in caplog.text
    assert caplog.text.count("DEBUG") == 1
    assert expected_output in caplog.text


def test_log_diffs_takes_another_level(caplog: Any, duplicates: pd.DataFrame) -> None:
    retriever.create_corpus.log_diffs(duplicates, level="WARNING")

    assert caplog.text.count("WARNING") == 1


@pytest.fixture(name="article_text")
def fixture_article_text() -> LiteralString:
    text = """Title

Source, 2020-12-04 05:26
Publicerat på webb.

Text."""
    return text


def test_fix_header_for_article_with_empty_line_after_title(article_text: LiteralString) -> None:
    expected_output = """Title
Source, 2020-12-04 05:26
Publicerat på webb.

Text."""

    assert retriever.create_corpus.fix_header(article_text) == expected_output


@pytest.fixture(name="article_text_multiline")
def fixture_article_text_multiline() -> LiteralString:
    text = """Title line one
Title line two
Title line three

Source, 2020-12-04 05:26
Sida 23
Publicerat på webb.

Paragraph.

Another paragraph."""
    return text


def test_fix_header_for_article_with_multiline_title(article_text_multiline: LiteralString) -> None:
    expected_output = """Title line one
Title line two
Title line three
Source, 2020-12-04 05:26
Sida 23
Publicerat på webb.

Paragraph.

Another paragraph."""

    assert retriever.create_corpus.fix_header(article_text_multiline) == expected_output


def test_extract_pages_without_a_number() -> None:
    assert retriever.create_corpus.extract_pages(["Title", "Sida", "Publicerat på webb."]) is None
    assert retriever.create_corpus.extract_pages(["Title", "Sida 23", "Publicerat på webb."]) == "23"


def test_extract_media_without_a_publicerat_line() -> None:
    assert retriever.create_corpus.extract_media(["Title", "Sida 23"]) is None


def test_extract_headers_logs_an_error_for_a_short_header(caplog: Any) -> None:
    assert retriever.create_corpus.extract_headers("Title\nPublicerat på webb.") == ["Title", "Publicerat på webb."]
    # a short header is not saved anywhere special any more, this log line is the only signal that it exists
    assert "Headers length is less than 3 in article starting with 'Title'" in caplog.text

    assert "Headers length is less than 3 in article starting with 'Title'" in caplog.text


def test_check_title_warns_on_mismatch(caplog: Any) -> None:
    retriever.create_corpus.check_title("Article title", "Different title\nBody.")

    assert "WARNING" in caplog.text
    assert "Title mismatch: toc 'Article title' but article starts with 'Different title'" in caplog.text


def test_check_title_stays_quiet_on_match(caplog: Any) -> None:
    retriever.create_corpus.check_title("Article title", "Article title\nBody.")

    assert caplog.text == ""


@pytest.fixture(name="run_folders", autouse=True)
def fixture_run_folders(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Send every run into folders under tmp_path instead of the real data/processed and outputs."""
    monkeypatch.setattr(retriever.create_corpus, "PROCESSED_FOLDER", str(tmp_path / "processed"))
    monkeypatch.setattr(retriever.create_corpus, "LOGS_FOLDER", str(tmp_path / "logs"))


def newest_run(root: Path) -> Path:
    """The folder of the latest run; the names are timestamps, so the last one in sorted order is the newest."""
    runs: list[Path] = sorted(path for path in root.iterdir() if path.is_dir())
    assert runs, f"no run folder under {root}"
    return runs[-1]


def run_main(folder: Path, **flags: Any) -> tuple[Path, Path]:
    """Run main() the way the command line does and hand back the article folder and log folder it just made."""
    retriever.create_corpus.main(str(folder), **flags)
    return newest_run(folder / "processed"), newest_run(folder / "logs")


def test_add_document_names_cuts_a_long_title_and_says_so(caplog: Any) -> None:
    long_title = "L" + "å" * 129  # the slug is the title lowercased and spaced with underscores
    corpus = pd.DataFrame([{"title": long_title, "source": "Source", "date": "2020-12-04 05:26", "media": "webb"}])

    named = retriever.create_corpus.add_document_names(corpus, "export.txt")

    assert named.filename[0] == "source_" + "l" + "å" * 99 + "_202012040526_webb.txt"
    assert [(r.levelname, r.getMessage()) for r in caplog.records if "Title cut" in r.getMessage()] == [
        ("DEBUG", f"Title cut to {retriever.create_corpus.MAX_TITLE_CHARS} characters: {long_title!r}")
    ]


def test_main_reads_a_table_of_contents_under_another_name(tmp_path: Path) -> None:
    (tmp_path / "export.txt").write_text(
        "Innehåll:\n"
        "\n"
        "> Title One, Source One, 2020-12-04 05:26\n"
        "\n\n"
        "Title One\nSource One, 2020-12-04 05:26\nPublicerat på webb.\n\nText one.\n",
        encoding="utf-8",
    )

    articles, _logs = run_main(tmp_path, toc_name="Innehåll:")

    assert [f.name for f in articles.iterdir()] == ["source_one_title_one_202012040526_webb.txt"]


def test_main_reports_how_many_credits_it_could_cut(tmp_path: Path, caplog: Any) -> None:
    separator = "=" * 78
    (tmp_path / "export.txt").write_text(
        "Innehållsförteckning:\n"
        "\n"
        "> Cut One, Source One, 2020-12-04 05:26\n"
        "\n"
        "> Kept One, Source One, 2020-12-04 05:26\n"
        "\n\n"
        "Cut One\nSource One, 2020-12-04 05:26\nPublicerat på webb.\n\nBild: Namn Namnsson/TT\n\nBrödtext.\n"
        f"\n{separator}\n\n"
        "Kept One\nSource One, 2020-12-04 05:26\nPublicerat på webb.\n\nBild: Namn Namnsson ligger bakom.\n\nBrödtext.\n",
        encoding="utf-8",
    )

    run_main(tmp_path, remove_captions=True)

    assert "Run summary: 2 articles read, 2 saved" in caplog.text
    assert "1 of 2 credits cut (50.0 %)" in caplog.text
    assert "Removing captions should be done with care" in caplog.text
    assert "Captions not recognised in export.txt: 1" in caplog.text
    assert ", 2 with missing values" in caplog.text


def test_main_warns_when_different_articles_share_a_filename(tmp_path: Path, caplog: Any) -> None:
    (tmp_path / "export.txt").write_text(
        "Innehållsförteckning:\n"
        "\n"
        "> Blixten: Här är läget, Source One, 2020-12-04 05:26\n"
        "\n"
        "> Blixten - Här är läget, Source One, 2020-12-04 05:26\n"
        "\n"
        "\n"
        "Blixten: Här är läget\nSource One, 2020-12-04 05:26\nPublicerat på webb.\n"
        "\nText one.\n"
        "==============================================================================\n"
        "\nBlixten - Här är läget\nSource One, 2020-12-04 05:26\nPublicerat på webb.\n"
        "\nText two.\n",
        encoding="utf-8",
    )

    articles, logs = run_main(tmp_path)

    # one counted line says it in run.log, the name of the colliding file is DEBUG detail
    assert "Filename collisions: 1, the names are at DEBUG" in caplog.text
    assert [r.levelname for r in caplog.records if "Different articles share the file" in r.getMessage()] == ["DEBUG"]
    saved = [f for f in articles.iterdir() if f.suffix == ".txt"]
    assert len(saved) == 1
    assert "Text two." in saved[0].read_text(encoding="utf-8")

    # the pair is listed, with the urls it has (none here) and how many copies were found
    duplicates = pd.read_csv(logs / "duplicates.csv", sep=";")
    assert duplicates["urls"].isna().all()
    assert duplicates["count"].tolist() == [2]


def test_main_keeps_both_copies_when_asked(tmp_path: Path, caplog: Any) -> None:
    """With the flag, copies that differ are two articles with two filenames instead of one overwriting the other."""
    (tmp_path / "export.txt").write_text(
        "Innehållsförteckning:\n"
        "\n"
        "> Blixten: Här är läget, Source One, 2020-12-04 05:26\n"
        "\n"
        "> Blixten - Här är läget, Source One, 2020-12-04 05:26\n"
        "\n\n"
        "Blixten: Här är läget\nSource One, 2020-12-04 05:26\nPublicerat på webb.\n\nText one.\n"
        "==============================================================================\n\n"
        "Blixten - Här är läget\nSource One, 2020-12-04 05:26\nPublicerat på webb.\n\nText two.\n",
        encoding="utf-8",
    )

    articles, logs = run_main(tmp_path, keep_all_copies=True)
    base = "source_one_blixten_här_är_läget_202012040526_webb"

    assert sorted(f.name for f in articles.iterdir() if f.suffix == ".txt") == [f"{base}.txt", f"{base}_2.txt"]
    assert "Text one." in (articles / f"{base}.txt").read_text(encoding="utf-8")
    assert "Text two." in (articles / f"{base}_2.txt").read_text(encoding="utf-8")

    # the index names are the file names, and nothing here was called a duplicate
    index = pd.read_csv(logs / "document_index.csv", sep=";", dtype={"year": str})
    assert list(index.document_name) == [base, f"{base}_2"]
    assert "Removed 0 duplicates" in caplog.text


def test_resolve_log_level_moves_one_step_per_flag() -> None:
    assert retriever.create_corpus.resolve_log_level(0) == "WARNING"
    assert retriever.create_corpus.resolve_log_level(1) == "INFO"
    assert retriever.create_corpus.resolve_log_level(2) == "DEBUG"
    assert retriever.create_corpus.resolve_log_level(3) == "TRACE"
    # more flags than levels, and a count that never comes from the command line, both stay inside the list
    assert retriever.create_corpus.resolve_log_level(9) == "TRACE"
    assert retriever.create_corpus.resolve_log_level(-1) == "WARNING"


def test_main_keeps_the_run_summary_only_when_asked(export_dir: Path) -> None:
    _articles, logs = run_main(export_dir)
    run_log = (logs / "run.log").read_text(encoding="utf-8")
    assert "Run summary" not in run_log
    assert "WARNING" in run_log  # a run keeps the problems it ran into, and nothing else

    _articles, logs = run_main(export_dir, verbose=1)
    assert "Run summary" in (logs / "run.log").read_text(encoding="utf-8")


def test_main_writes_the_per_article_detail_only_at_debug(export_dir: Path) -> None:
    _articles, logs = run_main(export_dir, verbose=1)
    assert "Removing header from article" not in (logs / "run.log").read_text(encoding="utf-8")

    _articles, logs = run_main(export_dir, verbose=2)
    assert "Removing header from article" in (logs / "run.log").read_text(encoding="utf-8")


class _ReversedListdir:
    """Stands in for the os module and hands back files in reverse order."""

    def __getattr__(self, name: str) -> Any:
        return getattr(os, name)

    def listdir(self, path: str) -> list[str]:
        return list(reversed(os.listdir(path)))


@pytest.fixture(name="export_dir")
def fixture_export_dir(tmp_path: Path) -> Path:
    """Two exports with three articles, so file order decides the ids."""
    toc = "Innehållsförteckning:\n\n{entries}\n\n\n"
    entry = "> Article {n}, Source One, 2020-12-0{day} 0{hour}:00\n"
    article = "Article {n}\nSource One, 2020-12-0{day} 0{hour}:00\nPublicerat på webb.\n\nText {n}.\n"
    two = (
        toc.format(entries=entry.format(n="One", day=4, hour=8) + entry.format(n="Two", day=4, hour=9))
        + article.format(n="One", day=4, hour=8)
        + "=" * 78
        + "\n\n"
        + article.format(n="Two", day=4, hour=9)
    )
    one = toc.format(entries=entry.format(n="Two", day=5, hour=9)) + article.format(n="Two", day=5, hour=9)
    (tmp_path / "a_export.txt").write_text(two, encoding="utf-8")
    (tmp_path / "b_export.txt").write_text(one, encoding="utf-8")
    return tmp_path


def test_main_keeps_the_urls_of_the_copies_it_drops(tmp_path: Path) -> None:
    """The dropped copies live only in duplicates.csv, so the kept article has to carry their urls too."""
    article = "Blixten\nSource One, 2020-12-04 05:26\nPublicerat på webb.\n\nText.\nLäs hela artikeln på {}"
    (tmp_path / "export.txt").write_text(
        "Innehållsförteckning:\n\n> Blixten, Source One, 2020-12-04 05:26\n\n> Blixten, Source One, 2020-12-04 05:26\n\n\n"
        + article.format("https://a.se")
        + "\n\n"
        + "=" * 78
        + "\n\n"
        + article.format("https://b.se"),
        encoding="utf-8",
    )

    _articles, logs = run_main(tmp_path)

    index = pd.read_csv(logs / "document_index.csv", sep=";", dtype={"year": str})
    assert len(index) == 1
    assert index.url[0] == "https://a.se, https://b.se"


def test_main_writes_articles_and_index(export_dir: Path, caplog: Any) -> None:
    output, logs = run_main(export_dir)

    saved = sorted(f.name for f in output.iterdir() if f.suffix == ".txt")
    assert saved == [
        "source_one_article_one_202012040800_webb.txt",
        "source_one_article_two_202012040900_webb.txt",
        "source_one_article_two_202012050900_webb.txt",
    ]
    assert (output / saved[0]).read_text(encoding="utf-8") == "Article One\n\nText One."
    assert "Run summary: 3 articles read, 3 saved" in caplog.text

    index = pd.read_csv(logs / "document_index.csv", sep=";", dtype={"year": str})  # year is a label in the file
    assert list(index.columns) == [
        "title",
        "source",
        "date",
        "media",
        "pages",
        "url",
        "date_time",
        "document_name",
        "filename",
        "year",
        "input_file",
        "document_id",
    ]
    assert list(index.document_id) == [0, 1, 2]
    assert list(index.input_file) == ["a_export.txt", "a_export.txt", "b_export.txt"]
    assert list(index.year.unique()) == ["2020"]
    assert not index.date_time.isna().any()
    assert (logs / "duplicates.csv").read_text(encoding="utf-8-sig").strip() == "document_name;source;date;media;urls;count"


def test_main_document_id_does_not_follow_filesystem_order(export_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, logs = run_main(export_dir)
    before = pd.read_csv(logs / "document_index.csv", sep=";")

    monkeypatch.setattr(retriever.create_corpus, "os", _ReversedListdir())
    _, logs = run_main(export_dir)
    after = pd.read_csv(logs / "document_index.csv", sep=";")

    assert dict(zip(after.document_name, after.document_id)) == dict(zip(before.document_name, before.document_id))


def test_get_articles_starts_below_the_last_toc_line(tmp_path: Path) -> None:
    article = "Title One\nSource One, 2020-12-04 05:26\nPublicerat på webb.\n\nText one."

    for blank_lines in (1, 2, 3):  # the export may write any number of them; the title line must stay
        file = tmp_path / f"input_{blank_lines}.txt"
        file.write_text(
            "Innehållsförteckning:\n\n> Title One, Source One, 2020-12-04 05:26\n" + "\n" * blank_lines + article + "\n",
            encoding="utf-8",
        )

        toc, offset = retriever.create_corpus.get_toc(str(file), "Innehållsförteckning:")

        assert [entry[0] for entry in toc] == ["Title One"]
        assert retriever.create_corpus.get_articles(str(file), offset) == [article], f"{blank_lines} blank lines"


def test_get_articles_drops_the_trailing_separator(tmp_path: Path) -> None:
    separator = "=" * 78
    file = tmp_path / "input.txt"
    file.write_text(f"first{separator}\n\nsecond{separator}\n", encoding="utf-8")

    assert retriever.create_corpus.get_articles(str(file), 1) == ["first", "second"]


def test_main_closes_its_log_file(export_dir: Path) -> None:
    _, logs = run_main(export_dir)
    written_during_the_run = (logs / "run.log").read_text(encoding="utf-8")

    logger.warning("Warning after the run was over")

    # a handler left behind would append this warning to the finished run's log
    assert (logs / "run.log").read_text(encoding="utf-8") == written_during_the_run


def test_remove_stop_words_from_article() -> None:
    article = "Ledare: Att tycka rätt.\n\nBrödtext."

    assert retriever.create_corpus.remove_stop_words_from_article(article, "Ledare|Krönika") == "Att tycka rätt.\n\nBrödtext."


def test_remove_stop_words_takes_the_words_as_text_not_as_a_pattern() -> None:
    assert retriever.create_corpus.remove_stop_words_from_article("AxB: Fel.\n\nBrödtext.", "A.B") == "AxB: Fel.\n\nBrödtext."
    assert retriever.create_corpus.remove_stop_words_from_article("Brödtext: hit.\n\nSlut.", "Ledare|") == "Brödtext: hit.\n\nSlut."


def test_main_logs_the_number_of_dropped_duplicates(tmp_path: Path, caplog: Any) -> None:
    titles = ["Blixten: Här är läget", "Blixten - Här är läget", "Blixten -  Här  är läget"]
    entries = "".join(f"> {title}, Source One, 2020-12-04 05:26\n" for title in titles)
    blocks = [f"{title}\nSource One, 2020-12-04 05:26\nPublicerat på webb.\n\nText {i}." for i, title in enumerate(titles, start=1)]
    (tmp_path / "export.txt").write_text(
        "Innehållsförteckning:\n\n" + entries + "\n\n" + ("\n" + "=" * 78 + "\n\n").join(blocks) + "\n",
        encoding="utf-8",
    )

    run_main(tmp_path)

    assert "Removed 2 duplicates" in caplog.text
    assert "Saving 1 unique articles" in caplog.text


def test_remove_copyright_string_drops_the_footer_separator() -> None:
    tail = "© Tidsskrift<br>Alla artiklar är skyddade av upphovsrättslagen."

    assert retriever.create_corpus.remove_copyright_string(f"Sista meningen. | |{tail}") == "Sista meningen."
    assert retriever.create_corpus.remove_copyright_string(f"Sista meningen.{tail}") == "Sista meningen."
    assert retriever.create_corpus.remove_copyright_string(f"Sista meningen.\n{tail}") == "Sista meningen."


def test_remove_copyright_string_tells_an_article_without_one_apart(caplog: Any) -> None:
    retriever.create_corpus.remove_copyright_string("Bara brödtext.")

    assert "No copyright string in article: 'Bara brödtext.'" in caplog.text
    assert "Copyright string not in last line" not in caplog.text


def test_remove_copyright_string_warns_when_it_is_not_in_the_last_line(caplog: Any) -> None:
    article = retriever.create_corpus.remove_copyright_string("Första raden med © Tidsskrift.\nSista raden.")

    assert "Copyright string not in last line of article: 'Första raden med © Tidsskrift.'" in caplog.text
    # the match runs to the end of the text, so a copyright string on an earlier line is left in place
    assert article == "Första raden med © Tidsskrift.\nSista raden."


def test_create_corpus_warns_when_the_copyright_string_leaves_retriever_behind(caplog: Any) -> None:
    toc: list[list[Any]] = [["Title", "Source One", "2020-12-04 05:26", 6]]
    article = "Title\nSource One, 2020-12-04 05:26\nPublicerat på webb.\n\nBrödtext. Retriever.\n© Tidsskrift"

    corpus = retriever.create_corpus.create_corpus(toc, [article], remove_copyright=True)

    assert corpus["article_text"].tolist() == ["Brödtext. Retriever."]
    assert "'Retriever' not removed from article 0" in caplog.text


def test_remove_captions_from_article_drops_the_credit_line() -> None:
    assert retriever.create_corpus.remove_captions_from_article("Bild: Namn Namnsson/TT\n\nBrödtext.") == "Brödtext."
    assert retriever.create_corpus.remove_captions_from_article("Gata. Bild: Namn Namnsson/TT") == "Gata."
    # the credit is only recognised when the name is capitalised the way the export writes it
    assert retriever.create_corpus.remove_captions_from_article("Bild: namn namnsson/TT Brödtext.") == "Bild: namn namnsson/TT Brödtext."
    # the two other markers the export really ends a credit at: end of the line, and the " |" separator
    assert retriever.create_corpus.remove_captions_from_article("Bild: Leif Leifsson/Arkiv") == ""
    assert retriever.create_corpus.remove_captions_from_article("Bild: Pär Pärsson | Ändamål för texten") == "Ändamål för texten"


def test_remove_captions_from_article_keeps_a_credit_glued_to_the_body(caplog: Any) -> None:
    """A credit with no marker after it says nothing about where it ends, so the body words stay and it is logged."""
    glued = "Bild: Nam Namnsson någonting någonting. Brödtext."

    assert retriever.create_corpus.remove_captions_from_article(glued) == glued
    # the line stays in the corpus, so the detail is for DEBUG; run.log gets one counted line per export from main
    assert [(r.levelname, r.getMessage()) for r in caplog.records if "Caption not recognised" in r.getMessage()] == [
        ("DEBUG", f"Caption not recognised: {glued}")
    ]


def test_cli_hands_main_to_typer(monkeypatch: pytest.MonkeyPatch) -> None:
    runs: list[Any] = []
    monkeypatch.setattr(typer, "run", runs.append)

    retriever.create_corpus.cli()

    assert runs == [retriever.create_corpus.main]
