"""Compare Retriever's tokens, sentences and tags with the output of pyriksprot_tagger for the same text.

The reference files are made by `scripts/dev/export_upstream_tags.py` with the models in `models/`. These tests need the
annotate extra and a complete model folder in `STANZA_DATADIR`; without them they are skipped.
"""

from pathlib import Path

import pytest

pytest.importorskip("stanza", reason="the parity tests need the annotate extra")
pytest.importorskip("nltk", reason="the sentence model needs nltk")

from tagging import StanzaTagger  # noqa: E402
from tokenization import SegmenterRepository  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"

# Token positions (0-based, in document order) where per-sentence tagging gives a different (lemma, pos, xpos) than
# tagging the whole text as one sentence, each with the reason.
DOCUMENTED_DIFFERENCES: dict[int, str] = {
    # The full stop after "(se bilaga 2)" ends the sentence here. Inside one long sentence the model tags it MID.
    35: "per-sentence call: a sentence-final full stop is tagged MAD, not MID",
}


def _read_rows(name: str) -> list[list[str]]:
    """Return the reference file as one list of `[token, lemma, pos, xpos]` rows per sentence (split on blank lines)."""
    sentences: list[list[str]] = [[]]
    for line in (FIXTURES / name).read_text(encoding="utf-8").split("\n"):
        if line == "":
            if sentences[-1]:
                sentences.append([])
        else:
            sentences[-1].append(line)
    return [sentence for sentence in sentences if sentence]


def _sample_sentences() -> list[list[str]]:
    text = (FIXTURES / "parity_sample.txt").read_text(encoding="utf-8").strip()
    return [[token for token, _, _ in sentence] for sentence in SegmenterRepository.sentences_of_tokens(text)]


@pytest.fixture(name="tagger", scope="module")
def fixture_tagger() -> StanzaTagger:
    import os  # noqa: PLC0415

    folder = os.environ.get("STANZA_DATADIR")
    if not folder:
        pytest.skip("STANZA_DATADIR is not set")
    try:
        return StanzaTagger(stanza_datadir=folder, use_gpu=False)
    except FileNotFoundError as error:
        pytest.skip(str(error))


def test_tokens_and_sentence_boundaries_match_upstream() -> None:
    upstream = [[row.split("\t")[0] for row in sentence] for sentence in _read_rows("parity_upstream_sentences.tsv")]

    assert _sample_sentences() == upstream


def test_one_sentence_reproduces_the_upstream_tags(tagger: StanzaTagger) -> None:
    upstream = [row.split("\t") for sentence in _read_rows("parity_upstream_single.tsv") for row in sentence]
    tokens = [token for sentence in _sample_sentences() for token in sentence]

    tagged = tagger.tag_sentence(tokens).tokens

    assert [(t.word, t.lemma, t.pos, t.xpos) for t in tagged] == [tuple(row) for row in upstream]


def test_per_sentence_tags_differ_from_upstream_only_where_documented(tagger: StanzaTagger) -> None:
    upstream = [tuple(row.split("\t")) for sentence in _read_rows("parity_upstream_single.tsv") for row in sentence]
    tagged = [token for sentence in tagger.tag_sentences(_sample_sentences()) for token in sentence.tokens]

    assert len(tagged) == len(upstream)
    differing = {i for i, (t, u) in enumerate(zip(tagged, upstream)) if (t.word, t.lemma, t.pos, t.xpos) != u}

    assert differing == set(DOCUMENTED_DIFFERENCES)
