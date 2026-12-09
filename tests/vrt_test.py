from pathlib import Path

import pytest

import vrt
from vrt import Sentence, TaggedText, Token, to_vrt, write_vrt


def test_to_vrt_writes_one_tab_separated_line_per_token() -> None:
    text = TaggedText(
        sentences=[
            Sentence(tokens=[Token("Hej", "hej", "IN", "IN"), Token("!", "!", "MID", "MID")]),
            Sentence(tokens=[Token("Två", "två", "PN", "PN")]),
        ],
    )

    assert to_vrt(text) == "Hej\thej\tIN\tIN\n!\t!\tMID\tMID\nTvå\ttvå\tPN\tPN\n"


def test_to_vrt_marks_neither_sentences_nor_documents() -> None:
    text = TaggedText(
        sentences=[
            Sentence(tokens=[Token("Hej", "hej", "IN", "IN")]),
            Sentence(tokens=[Token("Två", "två", "PN", "PN")]),
        ],
    )

    assert to_vrt(text) == "Hej\thej\tIN\tIN\nTvå\ttvå\tPN\tPN\n"


def test_to_vrt_skips_a_sentence_without_tokens() -> None:
    text = TaggedText(sentences=[Sentence(tokens=[]), Sentence(tokens=[Token("Hej", "hej", "IN", "IN")])])

    assert to_vrt(text) == "Hej\thej\tIN\tIN\n"


def test_to_vrt_writes_nothing_for_an_article_without_tokens() -> None:
    assert to_vrt(TaggedText()) == ""


def test_to_vrt_leaves_the_token_text_as_it_is() -> None:
    # there is no markup to escape, so characters that would need it in XML are written as they are
    text = TaggedText(sentences=[Sentence(tokens=[Token("A&B", "a&b", "PM", "PM"), Token("<c>", "<c>", "PM", "PM")])])

    assert to_vrt(text) == "A&B\ta&b\tPM\tPM\n<c>\t<c>\tPM\tPM\n"


@pytest.mark.parametrize(
    ("token", "message"),
    [
        (Token("ord\tfel", "ord", "NN", "NN"), "word holds a tab or a line break"),
        (Token("ord", "ord\nfel", "NN", "NN"), "lemma holds a tab or a line break"),
        (Token("ord", "", "NN", "NN"), "empty lemma"),
        (Token("ord", "ord", "NN", ""), "empty xpos"),
    ],
)
def test_validate_token_refuses_a_field_that_would_break_the_line(token: Token, message: str) -> None:
    with pytest.raises(vrt.InvalidTokenError, match=message):
        vrt.validate_token(token)


def test_to_vrt_refuses_a_broken_token() -> None:
    text = TaggedText(sentences=[Sentence(tokens=[Token("a\tb", "a", "NN", "NN")])])

    with pytest.raises(ValueError, match="word holds a tab"):
        to_vrt(text)


def test_write_vrt_makes_the_folder(tmp_path: Path) -> None:
    target = tmp_path / "year" / "document.vrt"

    write_vrt(target, TaggedText(sentences=[Sentence(tokens=[Token("Hej", "hej", "IN", "IN")])]))

    assert target.read_text(encoding="utf-8") == "Hej\thej\tIN\tIN\n"


def test_tokens_flattens_the_sentences_in_order() -> None:
    text = TaggedText(sentences=[Sentence([Token("a", "a", "NN", "NN")]), Sentence([Token("b", "b", "NN", "NN")])])

    assert [token.word for token in text.tokens()] == ["a", "b"]


def test_num_tokens_counts_every_sentence() -> None:
    sentences = [Sentence([Token("a", "a", "NN", "NN")]), Sentence([Token("b", "b", "NN", "NN")])]

    assert TaggedText(sentences=sentences).num_tokens == len(sentences)
