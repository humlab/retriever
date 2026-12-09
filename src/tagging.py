"""Tag pretokenized Swedish sentences with Stanza, using the models Språkbanken ships for SALDO/SUC.

Extracted from pyriksprot_tagger (pyriksprot_tagger/taggers/stanza_tagger.py) and reduced to what the
article pipeline needs: a sentence in, a sentence of `Token` out. `stanza` and `torch` are imported when
`StanzaTagger` is built, so the module stays importable without them.
"""

import hashlib
import os
from collections import Counter
from os.path import isdir, join
from typing import Any, Protocol

from loguru import logger

from vrt import Sentence, Token

# Språkbanken's model layout under the stanza data folder; the file names follow Sparv's naming.
STANZA_MODELS: dict[str, dict[str, str]] = {
    "sv": {
        "lem_model": join("lem", "sv_suc_lemmatizer.pt"),
        "pos_model": join("pos", "full_sv_talbanken_tagger.pt"),
        "pretrain_pos_model": join("pos", "full_sv_talbanken.pretrain.pt"),
    }
}

# Stanza reads the manifest and the Swedish word vectors even when every model path is given.
STANZA_MANIFEST = "resources.json"
STANZA_PRETRAIN_VECTORS = join("sv", "pretrain", "conll17.pt")

DEFAULT_LANGUAGE = "sv"
DEFAULT_PROCESSORS = "tokenize,lemma,pos"


class Tagger(Protocol):
    """What the pipeline needs from a tagger, so tests can stand in for Stanza."""

    folder: str
    fallbacks: Counter[str]
    identity: dict[str, str]

    def tag_sentences(self, sentences: list[list[str]]) -> list[Sentence]: ...


def resolve_stanza_datadir(stanza_datadir: str | None) -> str:
    """Return a usable model folder, or raise when there is none.

    Args:
        stanza_datadir (str | None): The folder given on the command line, or None.

    Returns:
        str: The folder, taken from `STANZA_DATADIR` when the argument is empty.

    Raises:
        FileNotFoundError: If the folder is unset or missing, or lacks the models this tagger loads.
    """
    folder = stanza_datadir or os.environ.get("STANZA_DATADIR")
    if not folder:
        raise FileNotFoundError("No Stanza model folder: pass --stanza-datadir or set STANZA_DATADIR")
    if not isdir(folder):
        raise FileNotFoundError(f"Stanza model folder does not exist: {folder}")

    expected = STANZA_MODELS[DEFAULT_LANGUAGE]
    required = (
        expected["lem_model"],
        expected["pos_model"],
        expected["pretrain_pos_model"],
        STANZA_MANIFEST,
        STANZA_PRETRAIN_VECTORS,
    )
    missing = [name for name in required if not os.path.isfile(join(folder, name))]
    if missing:
        raise FileNotFoundError(f"Stanza model folder {folder} is missing: {', '.join(missing)}")

    return folder


def file_sha256(path: str) -> str:
    """Return the SHA-256 of a file as hex, reading it in 1 MiB blocks."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while block := handle.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


class StanzaTagger:
    """Tag Swedish sentences with Stanza's lemma and part-of-speech models.

    The sentences arrive already split and tokenized, so Stanza is only asked for lemma, POS and XPOS.
    Feeding it pretokenized text keeps the tokenizer that produced the corpus in charge of token boundaries.
    """

    def __init__(
        self,
        stanza_datadir: str | None = None,
        language: str = DEFAULT_LANGUAGE,
        processors: str = DEFAULT_PROCESSORS,
        use_gpu: bool = True,
        num_threads: int | None = None,
    ) -> None:
        """Load the models.

        Args:
            stanza_datadir (str | None, optional): Model folder. Falls back to `STANZA_DATADIR`.
            language (str, optional): Language code. Only "sv" is set up. Defaults to "sv".
            processors (str, optional): Stanza processors. Defaults to "tokenize,lemma,pos".
            use_gpu (bool, optional): Use a GPU when one is present. Defaults to True.
            num_threads (int | None, optional): Value for `OMP_NUM_THREADS`. Defaults to None.

        Raises:
            FileNotFoundError: If the model folder or its models are missing.
            ImportError: If stanza is not installed.
        """
        # the folder is checked first, so a missing model folder is reported even when stanza is not installed
        folder = resolve_stanza_datadir(stanza_datadir)
        models = STANZA_MODELS.get(language)
        if models is None:
            raise ValueError(f"No Stanza model layout for language {language!r}")

        import stanza  # noqa: PLC0415 - imported here so the package works without the annotate extra

        if num_threads is not None:
            os.environ["OMP_NUM_THREADS"] = str(num_threads)

        options: dict[str, Any] = {
            "lang": language,
            "processors": processors,
            "dir": folder,
            "lemma_model_path": join(folder, models["lem_model"]),
            "pretrain_pos_model": join(folder, models["pretrain_pos_model"]),
            "pos_model_path": join(folder, models["pos_model"]),
            "tokenize_pretokenized": True,  # each line is one sentence of whitespace-separated tokens
            "tokenize_no_ssplit": True,
            "use_gpu": use_gpu,
            "download_method": None,  # the run must use only the local model folder, never the Stanza server
            "verbose": False,
        }

        logger.debug(f"stanza: processors={processors} datadir={folder} use_gpu={use_gpu}")
        self.folder: str = folder
        self.fallbacks: Counter[str] = Counter()
        self.identity: dict[str, str] = {"tagger": "stanza", "stanza_datadir": folder, "stanza_version": stanza.__version__}
        for key, name in (("lemma_model", "lem_model"), ("pos_model", "pos_model"), ("pretrain_pos_model", "pretrain_pos_model")):
            self.identity[key] = models[name]
            self.identity[f"{key}_sha256"] = file_sha256(join(folder, models[name]))
        self.nlp: Any = stanza.Pipeline(**options)

    def tag_sentence(self, tokens: list[str]) -> Sentence:
        """Tag one pretokenized sentence.

        Args:
            tokens (list[str]): The tokens of the sentence, in order.

        Returns:
            Sentence: The tokens with lemma, POS and XPOS.

        Raises:
            ValueError: If Stanza returns a different number of words than it was given.
        """
        if not tokens:
            return Sentence(tokens=[])

        document = self.nlp(" ".join(tokens))
        words = [word for sentence in document.sentences for word in sentence.words]

        if len(words) != len(tokens):
            raise ValueError(f"stanza returned {len(words)} words for {len(tokens)} tokens: {tokens!r}")

        tagged: list[Token] = []
        for original, word in zip(tokens, words):
            if not word.lemma:
                self.fallbacks["lemma"] += 1
            if not word.upos:
                self.fallbacks["pos"] += 1
            if not word.xpos:
                self.fallbacks["xpos"] += 1
            tagged.append(
                Token(
                    word=original,
                    lemma=word.lemma or original.lower(),
                    pos=word.upos or "X",
                    xpos=word.xpos or word.upos or "X",
                )
            )

        return Sentence(tokens=tagged)

    def tag_sentences(self, sentences: list[list[str]]) -> list[Sentence]:
        """Tag several pretokenized sentences.

        Args:
            sentences (list[list[str]]): Sentences, each a list of tokens.

        Returns:
            list[Sentence]: One tagged sentence per input sentence, in order.
        """
        return [self.tag_sentence(tokens) for tokens in sentences]
