"""Write a tagged document as plain VRT: one token per line, tab-separated, nothing else.

The file has no structural elements and no document attributes, so a document's metadata lives in
`document_index.csv` and `vrt_index.csv`. The columns are `word`, `lemma`, `pos` and `xpos`.
"""

from dataclasses import dataclass, field
from pathlib import Path

POSITIONAL_ATTRIBUTES: tuple[str, ...] = ("word", "lemma", "pos", "xpos")

FORBIDDEN_IN_TOKEN = ("\t", "\n", "\r")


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
        InvalidTokenError: If a field is empty or holds a tab or a line break, which would break the line format.
    """
    for name, value in zip(POSITIONAL_ATTRIBUTES, token.fields()):
        if not value:
            raise InvalidTokenError(f"empty {name} in token {token.word!r}")
        if any(bad in value for bad in FORBIDDEN_IN_TOKEN):
            raise InvalidTokenError(f"{name} holds a tab or a line break in token {token.word!r}: {value!r}")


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


def write_vrt(filename: str | Path, text: TaggedText) -> None:
    """Write `text` to `filename` as VRT, creating the folder when it is missing."""
    path = Path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_vrt(text), encoding="utf-8")
