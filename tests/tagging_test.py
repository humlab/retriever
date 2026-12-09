import sys
import types
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from tagging import StanzaTagger, resolve_stanza_datadir
from vrt import Token


def _model_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "models"
    for name in (
        "lem/sv_suc_lemmatizer.pt",
        "pos/full_sv_talbanken_tagger.pt",
        "pos/full_sv_talbanken.pretrain.pt",
        "resources.json",
        "sv/pretrain/conll17.pt",
    ):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text("", encoding="utf-8")
    return folder


class _Word:
    def __init__(self, lemma: str | None, upos: str | None, xpos: str | None) -> None:
        self.lemma = lemma
        self.upos = upos
        self.xpos = xpos


class _Document:
    def __init__(self, words: list[_Word]) -> None:
        self.sentences = [types.SimpleNamespace(words=words)]


class _Pipeline:
    """Records its options and hands back a document made of the words it was given."""

    options: dict[str, Any] = {}
    words: list[_Word] = []

    def __init__(self, **options: Any) -> None:
        _Pipeline.options = options

    def __call__(self, text: str) -> _Document:
        return _Document(_Pipeline.words)


@pytest.fixture(name="fake_stanza")
def fixture_fake_stanza(monkeypatch: pytest.MonkeyPatch) -> type[_Pipeline]:
    monkeypatch.setitem(sys.modules, "stanza", types.SimpleNamespace(Pipeline=_Pipeline, __version__="0.0-test"))
    return _Pipeline


@pytest.fixture(name="models")
def fixture_models(tmp_path: Path) -> Path:
    return _model_folder(tmp_path)


def test_the_pipeline_gets_the_model_paths_and_pretokenized_input(models: Path, fake_stanza: type[_Pipeline]) -> None:
    tagger = StanzaTagger(stanza_datadir=str(models), use_gpu=False, num_threads=2)

    options = fake_stanza.options
    assert options["pos_model_path"] == str(models / "pos" / "full_sv_talbanken_tagger.pt")
    assert options["lemma_model_path"] == str(models / "lem" / "sv_suc_lemmatizer.pt")
    assert options["pretrain_pos_model"] == str(models / "pos" / "full_sv_talbanken.pretrain.pt")
    assert options["tokenize_pretokenized"] is True
    assert options["use_gpu"] is False
    assert options["download_method"] is None
    assert options["lang"] == "sv"
    assert tagger.folder == str(models)


def test_tag_sentence_maps_the_stanza_words_to_tokens(models: Path, fake_stanza: type[_Pipeline]) -> None:
    fake_stanza.words = [_Word("vara", "VB", "VB.PRS.AKT"), _Word("god", "JJ", "JJ.POS")]
    tagger = StanzaTagger(stanza_datadir=str(models))

    sentence = tagger.tag_sentence(["är", "god"])

    assert sentence.tokens == [
        Token(word="är", lemma="vara", pos="VB", xpos="VB.PRS.AKT"),
        Token(word="god", lemma="god", pos="JJ", xpos="JJ.POS"),
    ]
    assert tagger.fallbacks == Counter()


def test_tag_sentence_falls_back_when_stanza_gives_no_lemma_or_tag(models: Path, fake_stanza: type[_Pipeline]) -> None:
    fake_stanza.words = [_Word(None, None, None)]
    tagger = StanzaTagger(stanza_datadir=str(models))

    sentence = tagger.tag_sentence(["Ord"])

    assert sentence.tokens == [Token("Ord", "ord", "X", "X")]
    assert tagger.fallbacks == Counter(lemma=1, pos=1, xpos=1)


def test_identity_names_the_models_and_their_hashes(models: Path, fake_stanza: type[_Pipeline]) -> None:
    tagger = StanzaTagger(stanza_datadir=str(models))

    empty_hash = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    assert tagger.identity == {
        "tagger": "stanza",
        "stanza_datadir": str(models),
        "stanza_version": "0.0-test",
        "lemma_model": "lem/sv_suc_lemmatizer.pt",
        "lemma_model_sha256": empty_hash,
        "pos_model": "pos/full_sv_talbanken_tagger.pt",
        "pos_model_sha256": empty_hash,
        "pretrain_pos_model": "pos/full_sv_talbanken.pretrain.pt",
        "pretrain_pos_model_sha256": empty_hash,
    }
    assert list(tagger.identity)[:3] == ["tagger", "stanza_datadir", "stanza_version"]


def test_tag_sentence_keeps_the_tokenizer_form_and_refuses_a_mismatch(models: Path, fake_stanza: type[_Pipeline]) -> None:
    fake_stanza.words = [_Word("ett", "DT", "DT.UTR.SIN.IND"), _Word("ord", "NN", "NN.UTR.SIN.IND")]
    tagger = StanzaTagger(stanza_datadir=str(models))

    with pytest.raises(ValueError, match="stanza returned 2 words for 3 tokens"):
        tagger.tag_sentence(["ett", "ord", "."])


def test_tag_sentence_of_nothing_is_an_empty_sentence(models: Path, fake_stanza: type[_Pipeline]) -> None:
    tagger = StanzaTagger(stanza_datadir=str(models))

    assert tagger.tag_sentence([]).tokens == []


def test_tag_sentences_keeps_the_input_order(models: Path, fake_stanza: type[_Pipeline]) -> None:
    fake_stanza.words = [_Word("ett", "DT", "DT")]
    tagger = StanzaTagger(stanza_datadir=str(models))

    assert [s.tokens[0].word for s in tagger.tag_sentences([["ett"], ["ett"]])] == ["ett", "ett"]


def test_a_folder_without_the_models_is_refused_before_stanza_is_loaded(tmp_path: Path) -> None:
    empty = tmp_path / "models"
    empty.mkdir()

    with pytest.raises(FileNotFoundError, match="is missing"):
        StanzaTagger(stanza_datadir=str(empty))


def test_the_model_folder_falls_back_to_the_environment(models: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STANZA_DATADIR", str(models))

    assert resolve_stanza_datadir(None) == str(models)


@pytest.mark.parametrize(
    "missing",
    [
        "lem/sv_suc_lemmatizer.pt",
        "pos/full_sv_talbanken_tagger.pt",
        "pos/full_sv_talbanken.pretrain.pt",
        "resources.json",
        "sv/pretrain/conll17.pt",
    ],
)
def test_each_required_file_is_checked_before_the_pipeline_is_built(models: Path, fake_stanza: type[_Pipeline], missing: str) -> None:
    fake_stanza.options = {}
    (models / missing).unlink()

    with pytest.raises(FileNotFoundError, match=f"is missing: {missing}"):
        StanzaTagger(stanza_datadir=str(models))

    assert fake_stanza.options == {}
