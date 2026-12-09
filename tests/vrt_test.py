import shutil
import subprocess
from pathlib import Path

import pytest

import vrt
from vrt import Sentence, TaggedText, Token, to_structured_vrt, to_vrt, write_vrt

ATTRIBUTES: dict[str, str] = {
    "id": "one",
    "title": "Rubrik",
    "source": "Kuriren",
    "date": "2020-12-04",
    "year": "2020",
    "media": "webb",
    "url": "https://example.org/1",
}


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
        (Token("ord\tfel", "ord", "NN", "NN"), "word holds a tab, line break or other control character"),
        (Token("ord", "ord\nfel", "NN", "NN"), "lemma holds a tab, line break or other control character"),
        (Token("ord", "", "NN", "NN"), "empty lemma"),
        (Token("ord", "ord", "NN", ""), "empty xpos"),
    ],
)
def test_validate_token_refuses_a_field_that_would_break_the_line(token: Token, message: str) -> None:
    with pytest.raises(vrt.InvalidTokenError, match=message):
        vrt.validate_token(token)


def test_to_vrt_refuses_a_broken_token() -> None:
    text = TaggedText(sentences=[Sentence(tokens=[Token("a\tb", "a", "NN", "NN")])])

    with pytest.raises(ValueError, match="word holds a tab, line break or other control character"):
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


def test_to_structured_vrt_writes_text_and_sentence_elements() -> None:
    text = TaggedText(
        sentences=[
            Sentence(tokens=[Token("Hej", "hej", "IN", "IN"), Token("!", "!", "MID", "MID")]),
            Sentence(tokens=[Token("Två", "två", "PN", "PN")]),
        ],
    )

    assert to_structured_vrt(text, ATTRIBUTES) == (
        '<text id="one" title="Rubrik" source="Kuriren" date="2020-12-04" year="2020" media="webb" url="https://example.org/1">\n'
        '<s id="one-1">\n'
        "Hej\thej\tIN\tIN\n"
        "!\t!\tMID\tMID\n"
        "</s>\n"
        '<s id="one-2">\n'
        "Två\ttvå\tPN\tPN\n"
        "</s>\n"
        "</text>\n"
    )


def test_to_structured_vrt_leaves_out_an_empty_url() -> None:
    text = TaggedText(sentences=[Sentence(tokens=[Token("Hej", "hej", "IN", "IN")])])
    expected = '<text id="one" title="Rubrik" source="Kuriren" date="2020-12-04" year="2020" media="webb">\n'

    with_empty_url = to_structured_vrt(text, {**ATTRIBUTES, "url": ""})
    without_url = to_structured_vrt(text, {name: value for name, value in ATTRIBUTES.items() if name != "url"})

    assert with_empty_url.startswith(expected)
    assert without_url.startswith(expected)
    assert "url=" not in with_empty_url + without_url


def test_to_structured_vrt_writes_an_article_without_tokens_as_an_empty_text() -> None:
    written = to_structured_vrt(TaggedText(), ATTRIBUTES)

    assert written.splitlines()[1:] == ["</text>"]


def test_to_structured_vrt_numbers_only_non_empty_sentences() -> None:
    a, b = Token("a", "a", "NN", "NN"), Token("b", "b", "NN", "NN")
    text = TaggedText(sentences=[Sentence([]), Sentence([a]), Sentence([]), Sentence([b])])

    lines = to_structured_vrt(text, ATTRIBUTES).splitlines()

    assert [line for line in lines if line.startswith("<s ")] == ['<s id="one-1">', '<s id="one-2">']
    assert lines.count("</s>") == len(["a", "b"])  # no element for the empty sentences


def test_to_structured_vrt_escapes_token_fields() -> None:
    text = TaggedText(
        sentences=[
            Sentence(
                tokens=[
                    Token("A&B", "a&b", "PM", "PM"),
                    Token("<c>", "<c>", "PM", "PM"),
                    Token('"', '"', "MID", "MID"),
                    Token("it's", "it's", "UO", "UO"),
                ]
            )
        ]
    )

    token_lines = to_structured_vrt(text, ATTRIBUTES).splitlines()[2:-2]

    assert token_lines == [
        "A&amp;B\ta&amp;b\tPM\tPM",
        "&lt;c&gt;\t&lt;c&gt;\tPM\tPM",
        "&quot;\t&quot;\tMID\tMID",
        "it&apos;s\tit&apos;s\tUO\tUO",
    ]


def test_to_structured_vrt_escapes_and_flattens_attribute_values() -> None:
    text = TaggedText(sentences=[Sentence(tokens=[Token("Hej", "hej", "IN", "IN")])])

    first_line = to_structured_vrt(text, {**ATTRIBUTES, "title": 'Tom & "Jerry" <x>\n\tny rad'}).splitlines()[0]

    assert 'title="Tom &amp; &quot;Jerry&quot; &lt;x&gt; ny rad"' in first_line


@pytest.mark.parametrize(
    ("attributes", "message"),
    [
        ({name: value for name, value in ATTRIBUTES.items() if name != "id"}, "non-empty id"),
        ({**ATTRIBUTES, "id": ""}, "non-empty id"),
        ({**ATTRIBUTES, "author": "N.N."}, "unknown <text> attributes: author"),
    ],
)
def test_to_structured_vrt_needs_an_id(attributes: dict[str, str], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        to_structured_vrt(TaggedText(), attributes)


@pytest.mark.parametrize("character", ["\x00", "\x1b", "\x85", "\u2028"])
def test_validate_token_refuses_a_control_character(character: str) -> None:
    with pytest.raises(vrt.InvalidTokenError, match="word holds a tab, line break or other control character"):
        vrt.validate_token(Token(f"a{character}b", "a", "NN", "NN"))


def test_to_structured_vrt_refuses_a_broken_token() -> None:
    text = TaggedText(sentences=[Sentence(tokens=[Token("ord", "a\tb", "NN", "NN")])])

    with pytest.raises(vrt.InvalidTokenError, match="lemma holds a tab, line break or other control character in token 'ord'"):
        to_structured_vrt(text, ATTRIBUTES)


def test_write_vrt_writes_structured_vrt_with_attributes(tmp_path: Path) -> None:
    text = TaggedText(sentences=[Sentence(tokens=[Token("Hej", "hej", "IN", "IN")])])

    write_vrt(tmp_path / "structured.vrt", text, ATTRIBUTES)
    write_vrt(tmp_path / "plain.vrt", text)

    assert (tmp_path / "structured.vrt").read_text(encoding="utf-8") == to_structured_vrt(text, ATTRIBUTES)
    assert (tmp_path / "plain.vrt").read_text(encoding="utf-8") == to_vrt(text)


def test_write_vrt_writes_no_file_for_a_broken_token(tmp_path: Path) -> None:
    text = TaggedText(sentences=[Sentence(tokens=[Token("a\tb", "a", "NN", "NN")])])

    with pytest.raises(vrt.InvalidTokenError):
        write_vrt(tmp_path / "broken.vrt", text, ATTRIBUTES)

    assert not (tmp_path / "broken.vrt").exists()


CWB_TOOLS = ("cwb-encode", "cwb-makeall", "cqp")


@pytest.mark.skipif(any(shutil.which(tool) is None for tool in CWB_TOOLS), reason="CWB is not installed")
def test_cwb_encodes_and_queries_structured_vrt(tmp_path: Path) -> None:
    folder = tmp_path / "vrt"
    marked = TaggedText(
        sentences=[
            Sentence(tokens=[Token("A&B", "a&b", "PM", "PM.NOM"), Token("<c>", "<c>", "PM", "PM.NOM")]),
            Sentence(tokens=[Token('"', '"', "MID", "MID"), Token("it's", "it's", "UO", "UO")]),
        ]
    )
    plain = TaggedText(sentences=[Sentence(tokens=[Token("Ett", "en", "DT", "DT.NEU.SIN.IND"), Token("ord", "ord", "NN", "NN")])])
    write_vrt(folder / "2019" / "one.vrt", marked, {**ATTRIBUTES, "id": "one", "year": "2019", "title": 'Tom & "Jerry" <x>'})
    write_vrt(folder / "2020" / "two.vrt", plain, {**ATTRIBUTES, "id": "two", "url": ""})

    data, registry = tmp_path / "cwb" / "data", tmp_path / "cwb" / "registry"
    data.mkdir(parents=True)
    registry.mkdir(parents=True)
    content = "".join(path.read_text(encoding="utf-8") for path in sorted(folder.glob("*/*.vrt")))
    encode = ["cwb-encode", "-c", "utf8", "-x", "-s", "-B", "-d", str(data), "-R", str(registry / "sample")]
    attributes = ["-P", "lemma", "-P", "pos", "-P", "xpos", "-S", "text:0+id+title+source+date+year+media+url", "-S", "s:0+id"]
    subprocess.run(encode + attributes, input=content, text=True, check=True, capture_output=True)
    subprocess.run(["cwb-makeall", "-r", str(registry), "-V", "SAMPLE"], check=True, capture_output=True)

    query = (
        'SAMPLE;\nset PrintStructures "text_title, s_id";\nshow +lemma +pos;\n'
        'A = [word="A&B"];\ncat A;\nB = [word="<c>"];\ncat B;\nC = [word="\\""];\ncat C;\n'
    )
    result = subprocess.run(["cqp", "-c", "-r", str(registry)], input=query, text=True, check=True, capture_output=True)

    assert "A&B/a&b" in result.stdout
    assert "<c>" in result.stdout
    assert 'Tom & "Jerry" <x>' in result.stdout
    assert "one-1" in result.stdout
    assert "one-2" in result.stdout  # the quote is in the second sentence
