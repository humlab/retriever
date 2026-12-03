import pytest

from tokenization import SegmenterRepository

# The sentence splitter unpickles a Punkt model and needs nltk; the tokenizer alone does not.
pytest.importorskip("nltk", reason="the sentence model needs nltk")


def test_tokens_splits_punctuation_from_words() -> None:
    assert SegmenterRepository.tokenize("Ett ord, ett till!") == ["Ett", "ord", ",", "ett", "till", "!"]


def test_tokens_keeps_a_known_abbreviation_with_its_period() -> None:
    assert SegmenterRepository.tokenize("Det är t.ex. bra.") == ["Det", "är", "t.ex.", "bra", "."]


def test_sentences_splits_on_sentence_ends() -> None:
    assert SegmenterRepository.sentences("Första meningen. Andra meningen? Tredje!") == [
        "Första meningen.",
        "Andra meningen?",
        "Tredje!",
    ]


def test_sentences_keeps_the_abbreviation_inside_one_sentence() -> None:
    assert SegmenterRepository.sentences("Det är t.ex. bra. Nästa mening.") == [
        "Det är t.ex. bra.",
        "Nästa mening.",
    ]


def test_sentences_of_tokens_returns_spans_inside_each_sentence() -> None:
    sentences = SegmenterRepository.sentences_of_tokens("Ett ord. Två ord.")

    assert [[token for token, _, _ in sentence] for sentence in sentences] == [["Ett", "ord", "."], ["Två", "ord", "."]]

    first = sentences[0][0]
    assert first == ("Ett", 0, 3)
    # the spans are counted inside each sentence, since that is the text the tokenizer was given
    assert sentences[1][0] == ("Två", 0, 3)


def test_sentences_of_tokens_keeps_the_paragraph_breaks_out_of_the_tokens() -> None:
    sentences = SegmenterRepository.sentences_of_tokens("Ett stycke.\n\nEtt annat stycke.")

    assert [[token for token, _, _ in sentence] for sentence in sentences] == [
        ["Ett", "stycke", "."],
        ["Ett", "annat", "stycke", "."],
    ]
