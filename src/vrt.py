"""Write a tagged document as structured or plain VRT, one token per line with tab-separated `word`, `lemma`, `pos`, `xpos`.

Structured VRT wraps the document in one `<text>` element whose attributes are `id`, `title`, `source`, `date`,
`year`, `media` and, when not empty, `url`. Each sentence with tokens is an `<s id="<id>-<n>">` element, numbered
from 1. Token fields and attribute values are XML-escaped (`&`, `<`, `>`, `"`, `'`), so CWB reads them back as written.

Plain VRT writes the token lines only, unescaped, with no elements; the document's metadata then lives only in
`document_index.csv` and `vrt_index.csv`.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

POSITIONAL_ATTRIBUTES: tuple[str, ...] = ("word", "lemma", "pos", "xpos")

TEXT_ATTRIBUTES: tuple[str, ...] = ("id", "title", "source", "date", "year", "media", "url")

# the same table as `pyriksprot.utility.XML_ESCAPES`; one `str.translate` call never escapes `&` twice
XML_ESCAPES: dict[int, str] = str.maketrans({"&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&apos;", '"': "&quot;"})

LINE_SEPARATORS = ("\u2028", "\u2029")

FLATTEN_IN_ATTRIBUTE = re.compile(r"[\s\x00-\x1f\x7f-\x9f]+")


def escape_xml(value: str) -> str:
    """Return `value` with `&`, `<`, `>`, `"` and `'` replaced by their XML entities."""
    return value.translate(XML_ESCAPES)


def attribute_value(value: str) -> str:
    """Return `value` as one escaped line for an XML attribute.

    Each run of whitespace or control characters becomes one space and the ends are stripped before escaping, so a
    title with line breaks or tabs is written, not rejected.
    """
    return escape_xml(FLATTEN_IN_ATTRIBUTE.sub(" ", value).strip())


def _is_forbidden(char: str) -> bool:
    return unicodedata.category(char) == "Cc" or char in LINE_SEPARATORS


@dataclass(frozen=True)
class Token:
    """One annotated token.

    Attributes:
        word (str): The token text as it appears in the corpus.
        lemma (str): The lemma, or the lowercased word when the tagger gives none.
        pos (str): The tag the Stanza model returns, in the SUC style (for example `NN`, `VB`, `MAD`). It is not a
            Universal POS tag.
        xpos (str): The morphosyntactic form of the tag (for example `NN.UTR.SIN.IND.NOM`).
    """

    word: str
    lemma: str
    pos: str
    xpos: str

    def fields(self) -> tuple[str, str, str, str]:
        """Return the positional attributes in the order VRT writes them."""
        return (self.word, self.lemma, self.pos, self.xpos)


@dataclass
class Sentence:
    """One sentence: its tokens, in order."""

    tokens: list[Token] = field(default_factory=list)


@dataclass
class TaggedText:
    """One document, ready to be written as a VRT file.

    Attributes:
        sentences (list[Sentence]): The sentences of the document, in reading order.
    """

    sentences: list[Sentence] = field(default_factory=list)

    def tokens(self) -> list[Token]:
        """Return every token of the document, sentence by sentence."""
        return [token for sentence in self.sentences for token in sentence.tokens]

    @property
    def num_tokens(self) -> int:
        """The number of tokens in the document."""
        return sum(len(sentence.tokens) for sentence in self.sentences)


class InvalidTokenError(ValueError):
    """A token field that cannot be written as part of one VRT line."""


def validate_token(token: Token) -> None:
    """Raise when a token cannot be written as one VRT line.

    Args:
        token (Token): The token to check.

    Raises:
        InvalidTokenError: If a field is empty, or holds a control character (Unicode category `Cc`, which covers tab,
            line feed and carriage return) or U+2028 or U+2029, which would break the line format.
    """
    for name, value in zip(POSITIONAL_ATTRIBUTES, token.fields()):
        if not value:
            raise InvalidTokenError(f"empty {name} in token {token.word!r}")
        if any(_is_forbidden(char) for char in value):
            raise InvalidTokenError(f"{name} holds a tab, line break or other control character in token {token.word!r}: {value!r}")


def to_vrt(text: TaggedText) -> str:
    """Serialize a tagged document as plain VRT.

    Args:
        text (TaggedText): The document.

    Returns:
        str: One tab-separated line per token, ending with a newline. Sentence ends are not marked.

    Raises:
        InvalidTokenError: If a token field would break the line format.
    """
    lines: list[str] = []
    for token in text.tokens():
        validate_token(token)
        lines.append("\t".join(token.fields()))

    return "".join(f"{line}\n" for line in lines)


def to_structured_vrt(text: TaggedText, attributes: dict[str, str]) -> str:
    """Serialize a tagged document as structured VRT, with one `<text>` element and one `<s>` per sentence.

    Args:
        text (TaggedText): The document.
        attributes (dict[str, str]): The `<text>` attributes, keyed by names in `TEXT_ATTRIBUTES`. `id`, `title`,
            `source`, `date`, `year` and `media` are always written, empty when missing; `url` only when not empty.

    Returns:
        str: The `<text>` line, then for each sentence with tokens an `<s id="<id>-<n>">` line, its escaped token
        lines and `</s>`, then `</text>`. Every line ends with a newline. Sentences without tokens are not numbered.

    Raises:
        ValueError: If `id` is missing or empty, or a key is not in `TEXT_ATTRIBUTES`.
        InvalidTokenError: If a token field would break the line format.
    """
    unknown = sorted(set(attributes) - set(TEXT_ATTRIBUTES))
    if unknown:
        raise ValueError(f"unknown <text> attributes: {', '.join(unknown)}")
    if not attributes.get("id"):
        raise ValueError("a <text> element needs a non-empty id")

    pairs = [f'{name}="{attribute_value(attributes.get(name, ""))}"' for name in TEXT_ATTRIBUTES if name != "url" or attributes.get("url")]
    text_id = attribute_value(attributes["id"])
    lines: list[str] = [f"<text {' '.join(pairs)}>"]
    number = 0
    for sentence in text.sentences:
        if not sentence.tokens:
            continue
        number += 1
        lines.append(f'<s id="{text_id}-{number}">')
        for token in sentence.tokens:
            validate_token(token)
            lines.append("\t".join(escape_xml(value) for value in token.fields()))
        lines.append("</s>")
    lines.append("</text>")

    return "".join(f"{line}\n" for line in lines)


def write_vrt(filename: str | Path, text: TaggedText, attributes: dict[str, str] | None = None) -> None:
    """Write `text` to `filename`, creating the folder when it is missing.

    Args:
        filename (str | Path): The file to write.
        text (TaggedText): The document.
        attributes (dict[str, str] | None, optional): The `<text>` attributes. Defaults to None, which writes plain VRT;
            otherwise structured VRT is written.

    Raises:
        ValueError: If the document cannot be serialized; nothing is written then.
    """
    content = to_vrt(text) if attributes is None else to_structured_vrt(text, attributes)
    path = Path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
