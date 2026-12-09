from pathlib import Path

import pytest

import annotate_corpus
from dehyphenation import store_dict
from tagging import resolve_stanza_datadir
from vrt import Sentence, Token

pytest.importorskip("nltk", reason="the sentence model needs nltk")


def test_resolve_stanza_datadir_uses_the_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    models = _model_folder(tmp_path)
    monkeypatch.setenv("STANZA_DATADIR", str(models))

    assert resolve_stanza_datadir(None) == str(models)


def test_resolve_stanza_datadir_refuses_no_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("STANZA_DATADIR", raising=False)

    with pytest.raises(FileNotFoundError, match="pass --stanza-datadir or set STANZA_DATADIR"):
        resolve_stanza_datadir(None)


def test_resolve_stanza_datadir_refuses_a_missing_folder(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="does not exist"):
        resolve_stanza_datadir(str(tmp_path / "missing"))


def test_resolve_stanza_datadir_names_the_models_that_are_missing(tmp_path: Path) -> None:
    folder = tmp_path / "models"
    folder.mkdir()

    with pytest.raises(FileNotFoundError, match="is missing: lem/sv_suc_lemmatizer.pt"):
        resolve_stanza_datadir(str(folder))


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


class FakeTagger:
    folder: str = "/models/stanza"

    def tag_sentences(self, sentences: list[list[str]]) -> list[Sentence]:
        return [
            Sentence(tokens=[Token(word=token, lemma=token.lower(), pos="NN", xpos="NN.UTR.SIN") for token in tokens])
            for tokens in sentences
        ]


@pytest.fixture(name="corpus_folder")
def fixture_corpus_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "processed"
    folder.mkdir()
    (folder / "one.txt").write_text("Rubrik\n\nRegering-\nens beslut.\n", encoding="utf-8")
    return folder


def test_main_writes_a_run_folder_with_vrt_index_and_log(corpus_folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(annotate_corpus, "StanzaTagger", lambda **_: FakeTagger())

    annotate_corpus.main(
        source=str(corpus_folder),
        output_folder=str(tmp_path / "vrt"),
        dehyphen_folder=str(tmp_path / "dehyphen"),
        verbose=1,
    )

    run = next((tmp_path / "vrt").iterdir())
    assert (run / "one.vrt").is_file()
    assert (run / "vrt_index.csv").is_file()
    log = (run / "run.log").read_text(encoding="utf-8")
    assert "1 dashed forms: 0 resolved, 1 left dashed" in log
    assert "Run summary: 1 documents, 4 tokens" in log


def test_main_dehyphenates_by_default_and_can_be_turned_off(corpus_folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(annotate_corpus, "StanzaTagger", lambda **_: FakeTagger())
    frequencies = tmp_path / "word-frequencies.pkl"

    store_dict({"regeringens": 10}, str(frequencies))

    annotate_corpus.main(
        source=str(corpus_folder),
        output_folder=str(tmp_path / "with"),
        dehyphen_folder=str(tmp_path / "dehyphen"),
        word_frequencies=str(frequencies),
        verbose=1,
    )
    annotate_corpus.main(
        source=str(corpus_folder),
        output_folder=str(tmp_path / "without"),
        dehyphen=False,
        verbose=1,
    )

    with_dehyphen = next((tmp_path / "with").glob("*/one.vrt")).read_text(encoding="utf-8")
    without_dehyphen = next((tmp_path / "without").glob("*/one.vrt")).read_text(encoding="utf-8")

    assert "Regeringens\tregeringens" in with_dehyphen
    assert "Regering-\tregering-" in without_dehyphen


def test_main_keeps_the_whitelist_between_runs(corpus_folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(annotate_corpus, "StanzaTagger", lambda **_: FakeTagger())

    annotate_corpus.main(
        source=str(corpus_folder),
        output_folder=str(tmp_path / "vrt"),
        dehyphen_folder=str(tmp_path / "dehyphen"),
        verbose=1,
    )

    assert (tmp_path / "dehyphen" / "dehyphen_whitelist.txt.gz").is_file()
    assert (tmp_path / "dehyphen" / "dehyphen_unresolved.txt.gz").is_file()


def test_main_stops_before_writing_when_a_model_file_is_missing(corpus_folder: Path, tmp_path: Path) -> None:
    models = _model_folder(tmp_path)
    (models / "sv" / "pretrain" / "conll17.pt").unlink()
    output = tmp_path / "vrt"

    with pytest.raises(FileNotFoundError, match="sv/pretrain/conll17.pt"):
        annotate_corpus.main(
            source=str(corpus_folder),
            output_folder=str(output),
            stanza_datadir=str(models),
            dehyphen_folder=str(tmp_path / "dehyphen"),
        )

    assert list(output.glob("*/*.vrt")) == []
