# ruff: noqa: PLR2004 - the tests compare with the row and token counts of small synthetic corpora
from pathlib import Path
from typing import Any

import pytest

from dehyphenation import (
    ParagraphMergeStrategy,
    SwedishDehyphenator,
    find_dashed_words,
    store_dict,
)


@pytest.fixture(name="dehyphenator")
def fixture_dehyphenator(tmp_path: Path) -> SwedishDehyphenator:
    frequencies = {
        "regeringen": 100,
        "regeringens": 50,
        "välfärd": 80,
        "väl": 20,
        "färd": 10,
        "hus": 40,
        "båten": 40,
    }
    return SwedishDehyphenator(data_folder=str(tmp_path), word_frequencies=frequencies)


def test_dehyphen_joins_a_word_the_frequencies_favour(dehyphenator: SwedishDehyphenator) -> None:
    assert dehyphenator.dehyphen_text("Regering-\nens beslut") == "Regeringens beslut"


def test_dehyphen_keeps_a_compound_that_is_written_with_a_hyphen(dehyphenator: SwedishDehyphenator) -> None:
    # an uppercase abbreviation followed by a lowercase word is a compound the export really hyphenates
    assert dehyphenator.dehyphen_text("EU-\nprojektet") == "EU-projektet"


def test_dehyphen_keeps_the_paragraph_breaks(dehyphenator: SwedishDehyphenator) -> None:
    text = "Första stycket.\n\nAndra stycket med väl-\nfärd."

    assert dehyphenator.dehyphen_text(text) == "Första stycket.\n\nAndra stycket med välfärd."


def test_dehyphen_keeps_a_hyphen_that_ends_a_paragraph(dehyphenator: SwedishDehyphenator) -> None:
    # the next paragraph starts a new sentence, so the hyphen is not an end-of-line hyphenation to undo
    assert dehyphenator.dehyphen_text("Ett ord-\n\nNytt stycke.") == "Ett ord-\n\nNytt stycke."


def test_dehyphen_leaves_a_word_it_cannot_decide(dehyphenator: SwedishDehyphenator) -> None:
    # both halves are known words and neither reading is more frequent, so it stays as written
    assert dehyphenator.dehyphen_text("hus-\nbåten") == "hus- båten"
    assert "hus- båten" in dehyphenator.unresolved


@pytest.mark.parametrize("frequencies", [{}, {"nyhetstext": 5, "nyhets-text": 5}])
def test_missing_or_tied_frequencies_leave_a_form_for_review(tmp_path: Path, frequencies: dict[str, int]) -> None:
    dehyphenator = SwedishDehyphenator(data_folder=str(tmp_path), word_frequencies=frequencies)

    assert dehyphenator.dehyphen_text("Nyhets-\ntext") == "Nyhets- text"
    assert dehyphenator.unresolved == {"Nyhets- text"}
    assert (dehyphenator.report.detected, dehyphenator.report.resolved, dehyphenator.report.left_dashed) == (1, 0, 1)


def test_existing_hyphenated_words_are_not_candidates(tmp_path: Path) -> None:
    dehyphenator = SwedishDehyphenator(data_folder=str(tmp_path), word_frequencies={"nordväst": 10})

    assert dehyphenator.dehyphen_text("Det är nord-väst.") == "Det är nord-väst."
    assert dehyphenator.report.detected == 0


def test_repeated_candidates_are_counted_per_occurrence(tmp_path: Path) -> None:
    dehyphenator = SwedishDehyphenator(data_folder=str(tmp_path), word_frequencies={"välfärd": 10})

    assert dehyphenator.dehyphen_text("väl-\nfärd och väl-\nfärd") == "välfärd och välfärd"
    assert (dehyphenator.report.detected, dehyphenator.report.resolved, dehyphenator.report.left_dashed) == (2, 2, 0)


def test_frequencies_can_favour_the_hyphenated_form(tmp_path: Path) -> None:
    dehyphenator = SwedishDehyphenator(data_folder=str(tmp_path), word_frequencies={"väl-färd": 10, "välfärd": 2})

    assert dehyphenator.dehyphen_text("väl-\nfärd") == "väl-färd"


def test_report_counts_what_was_detected_and_decided(dehyphenator: SwedishDehyphenator) -> None:
    text = "Regering-\nens beslut och hus-\nbåten"
    dehyphenator.dehyphen_text(text)

    assert dehyphenator.report.detected == len(find_dashed_words("Regering- ens beslut och hus- båten"))
    assert dehyphenator.report.resolved == 1
    assert dehyphenator.report.left_dashed == 1


def test_report_says_what_the_counts_mean(dehyphenator: SwedishDehyphenator) -> None:
    dehyphenator.dehyphen_text("Regering-\nens beslut")

    assert str(dehyphenator.report) == "1 dashed forms: 1 resolved, 0 left dashed, 1 added to the whitelist"


def test_report_counts_whitelist_additions_once(dehyphenator: SwedishDehyphenator) -> None:
    dehyphenator.dehyphen_text("Regering-\nens beslut och Regering-\nens plan")

    assert dehyphenator.report.resolved == 2
    assert dehyphenator.report.whitelist_added == 1


def test_detected_equals_resolved_plus_left_dashed(dehyphenator: SwedishDehyphenator) -> None:
    dehyphenator.dehyphen_text("Regering-\nens beslut, hus-\nbåten, EU-\nprojektet och qwx-\nzyv")

    report = dehyphenator.report
    assert report.detected == 4
    assert report.left_dashed >= 1
    assert report.detected == report.resolved + report.left_dashed


def test_report_adds_up_over_calls(dehyphenator: SwedishDehyphenator) -> None:
    texts = ["Regering-\nens beslut", "EU-\nprojektet"]
    for text in texts:
        dehyphenator.dehyphen_text(text)

    assert dehyphenator.report.detected == len(texts)
    assert dehyphenator.report.resolved == len(texts)


def test_a_conjunction_between_the_halves_is_not_a_hyphenation(dehyphenator: SwedishDehyphenator) -> None:
    assert find_dashed_words("klimat- och miljöpolitik") == []
    assert find_dashed_words("klimat- politiken") == ["klimat- politiken"]
    # inside a paragraph a line break reads as a space, so the halves are looked at together
    assert dehyphenator.dehyphen_text("Regering-\nens beslut") == "Regeringens beslut"


def test_without_word_frequencies_the_rules_and_the_whitelist_still_work(tmp_path: Path, caplog: Any) -> None:
    dehyphenator = SwedishDehyphenator(data_folder=str(tmp_path))

    assert "no word frequencies" in caplog.text
    assert dehyphenator.dehyphen_text("EU-\nprojektet") == "EU-projektet"


@pytest.mark.parametrize("reviewed", ["husbåten", "hus-båten"])
def test_the_whitelist_survives_a_new_instance(tmp_path: Path, reviewed: str) -> None:
    first = SwedishDehyphenator(data_folder=str(tmp_path), word_frequencies={})
    first.dehyphen_text("hus-\nbåten")
    first.flush()

    second = SwedishDehyphenator(data_folder=str(tmp_path), word_frequencies={})
    assert second.unresolved == {"hus- båten"}
    second.add_to_whitelist(reviewed)
    assert not second.unresolved
    second.flush()

    third = SwedishDehyphenator(data_folder=str(tmp_path), word_frequencies={})
    assert not third.unresolved
    assert third.is_whitelisted(reviewed)
    assert third.dehyphen_text("hus-\nbåten") == reviewed


def test_direct_whitelist_edits_are_used(tmp_path: Path) -> None:
    dehyphenator = SwedishDehyphenator(data_folder=str(tmp_path), word_frequencies={})
    dehyphenator.whitelist.add("nyhetstext")

    assert dehyphenator.dehyphen_text("Nyhets-\ntext") == "Nyhetstext"


def test_merge_paragraph_strategies(tmp_path: Path) -> None:
    text = "Ett\n\nTvå"

    assert SwedishDehyphenator(tmp_path.as_posix(), {}).dehyphen_text(text) == text
    assert (
        SwedishDehyphenator(tmp_path.as_posix(), {}, ParagraphMergeStrategy.MergeIfWordsOnlySeparatedByTwoNewlines).dehyphen_text(text)
        == "Ett Två"
    )
    assert SwedishDehyphenator(tmp_path.as_posix(), {}, ParagraphMergeStrategy.MergeAll).dehyphen_text(text) == "Ett Två"


def test_a_word_frequency_file_is_read_when_one_is_given(tmp_path: Path) -> None:
    filename = tmp_path / "word-frequencies.pkl"
    store_dict({"regeringen": 10}, str(filename))

    dehyphenator = SwedishDehyphenator(data_folder=str(tmp_path), word_frequencies=str(filename))

    assert dehyphenator.word_frequencies == {"regeringen": 10}
