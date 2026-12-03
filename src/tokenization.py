"""
The MIT License (MIT)

Copyright (c) 2012-2018 Språkbanken, University of Gothenburg

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

Extracted from pyriksprot (pyriksprot/foss/sparv_tokenize.py), which copied it out of Sparv 4.0.0.
The tokenizer rules and the bundled resources are unchanged; the module only resolves the resources
next to itself and keeps the two segmenters this package needs.
"""

import pickle
import re
from abc import ABC, abstractmethod
from functools import cache
from pathlib import Path
from typing import Any, Iterable

RESOURCES_FOLDER: Path = Path(__file__).resolve().parent / "resources"
MODEL_FILENAME: Path = RESOURCES_FOLDER / "bettertokenizer.sv"
SALDO_TOKENS_FILENAME: Path = RESOURCES_FOLDER / "bettertokenizer.sv.saldo-tokens"
SENTENCER_MODEL_FILENAME: Path = RESOURCES_FOLDER / "punkt-nltk-svenska.pickle"

Span = tuple[str, int, int]

# pylint: disable=no-else-continue, attribute-defined-outside-init


class ISegmenter(ABC):
    @abstractmethod
    def tokenize(self, s: str) -> Iterable[str]:
        return []

    @abstractmethod
    def span_tokenize(self, s: str) -> Iterable[tuple[int, int]]:
        return []

    def tokenize2(self, s: str) -> list[Span]:
        """Return `(text, start, end)` for each token."""
        return [(s[x:y], x, y) for x, y in self.span_tokenize(s)]


class BetterWordTokenizer(ISegmenter):
    """A word tokenizer based on the PunktWordTokenizer code.

    Heavily modified to add support for custom regular expressions, wordlists, and external configuration files.
    http://nltk.googlecode.com/svn/trunk/doc/api/nltk.tokenize.punkt.PunktSentenceTokenizer-class.html
    """

    # Format for the complete regular expression to be used for tokenization
    _word_tokenize_fmt = r"""(
        %(misc)s
        |
        %(multi)s
        |
        (?:(?:(?<=^)|(?<=\s))%(number)s(?=\s|$))  # Numbers with decimal mark
        |
        (?=[^%(start)s])
        (?:%(tokens)s%(abbrevs)s(?<=\s)(?:[^\.\s]+\.){2,}|\S+?)  # Accept word characters until end is found
        (?= # Sequences marking a word's end
            \s|                                 # White-space
            $|                                  # End-of-string
            (?:[%(within)s])|%(multi)s|         # Punctuation
            [%(end)s](?=$|\s|(?:[%(within)s])|%(multi)s)  # Misc characters if at end of word
        )
        |
        \S
    )"""

    # Used to realign punctuation that should be included in a sentence although it follows the period (or ?, !).
    re_boundary_realignment = re.compile(r'[“”"\')\]}]+?(?:\s+|(?=--)|$)', re.MULTILINE)
    re_punctuated_token = re.compile(r"\w.*\.$", re.UNICODE)

    def __init__(self, model: str | Path = MODEL_FILENAME, token_list: str | Path | None = SALDO_TOKENS_FILENAME) -> None:  # noqa: C901, PLR0912 - the loop reads Sparv's config file format
        """Parse the configuration file `model` and, when given, the word list `token_list`."""
        self.case_sensitive: bool = False
        self.patterns: dict[str, Any] = {"misc": [], "tokens": []}
        self.abbreviations: set[str] = set()
        self._re_word_tokenizer: re.Pattern[str] | None = None
        in_abbr = False

        if token_list:
            with open(token_list, encoding="UTF-8") as saldotokens:
                self.patterns["tokens"] = [re.escape(t.strip()) for t in saldotokens.readlines()]

        with open(model, encoding="UTF-8") as conf:
            for line in conf:
                if line.startswith("#") or not line.strip():
                    continue
                if not in_abbr:
                    if line.strip() == "abbreviations:":
                        in_abbr = True
                        continue
                    try:
                        key, val = line.strip().split(None, 1)
                    except ValueError:
                        raise ValueError(f"Error parsing configuration file: {line!r}") from None
                    key = key[:-1]

                    if key == "case_sensitive":
                        self.case_sensitive = val.lower() == "true"
                    elif key.startswith("misc_"):
                        self.patterns["misc"].append(val)
                    elif key in ("start", "within", "end"):
                        self.patterns[key] = re.escape(val)
                    elif key in ("multi", "number"):
                        self.patterns[key] = val
                    elif key == "token_list":
                        pass  # kept for files that still name the word list here
                    else:
                        raise ValueError(f"Unknown option: {key}")
                else:
                    self.abbreviations.add(line.strip())

    def _word_tokenizer_re(self) -> re.Pattern[str]:
        """Compile and return a regular expression for word tokenization."""
        if self._re_word_tokenizer is not None:
            return self._re_word_tokenizer

        modifiers = (re.UNICODE | re.VERBOSE) if self.case_sensitive else (re.UNICODE | re.VERBOSE | re.IGNORECASE)
        compiled = re.compile(
            self._word_tokenize_fmt
            % {
                "tokens": ("(?:" + "|".join(self.patterns["tokens"]) + ")|") if self.patterns["tokens"] else "",
                "abbrevs": (("(?:" + "|".join(re.escape(a + ".") for a in self.abbreviations) + ")|") if self.abbreviations else ""),
                "misc": "|".join(self.patterns["misc"]),
                "number": self.patterns["number"],
                "within": self.patterns["within"],
                "multi": self.patterns["multi"],
                "start": self.patterns["start"],
                "end": self.patterns["end"],
            },
            modifiers,
        )
        self._re_word_tokenizer = compiled
        return compiled

    def word_tokenize(self, s: str) -> list[str]:
        """Tokenize a string to split off punctuation other than periods."""
        words = self._word_tokenizer_re().findall(s)
        if not words:
            return words
        pos = len(words) - 1

        # Split sentence-final . from the final word.
        # i.e., "peter." "piper." ")" => "peter." "piper" "." ")"
        # but not "t.ex." => "t.ex" "."
        while pos >= 0 and self.re_boundary_realignment.match(words[pos]):
            pos -= 1
        endword = words[pos]
        if self.re_punctuated_token.search(endword):
            endword = endword[:-1]
            if endword not in self.abbreviations:
                words[pos] = endword
                words.insert(pos + 1, ".")

        return words

    def span_tokenize(self, s: str) -> Iterable[tuple[int, int]]:
        """Tokenize `s` and return the span of each token."""
        begin = 0
        for w in self.word_tokenize(s):
            begin = s.find(w, begin)
            yield begin, begin + len(w)
            begin += len(w)

    def tokenize(self, s: str) -> Iterable[str]:
        for x, y in self.span_tokenize(s):
            yield s[x:y]


class BetterSentenceTokenizer(ISegmenter):
    """Split text into sentences with the Punkt model trained on Swedish."""

    def __init__(self, model_path: str | Path = SENTENCER_MODEL_FILENAME) -> None:
        import nltk  # noqa: PLC0415 - the sentence model is only needed when sentences are asked for

        with open(model_path, "rb") as fp:
            train_text = pickle.load(fp, encoding="UTF-8")
        self.segmenter = nltk.PunktSentenceTokenizer(train_text)

    def span_tokenize(self, s: str) -> Iterable[tuple[int, int]]:
        for a, b in self.segmenter.span_tokenize(s):
            if s[a:b].strip():
                yield (a, b)

    def tokenize(self, s: str) -> Iterable[str]:
        for a, b in self.span_tokenize(s):
            yield s[a:b]


class SegmenterRepository:
    """Hand out one shared instance of each segmenter, since building them reads files."""

    @staticmethod
    @cache
    def tokenizer() -> BetterWordTokenizer:
        return BetterWordTokenizer()

    @staticmethod
    @cache
    def sentenizer() -> BetterSentenceTokenizer:
        return BetterSentenceTokenizer()

    @staticmethod
    def sentences(text: str) -> list[str]:
        """Split `text` into the sentences a reader would see."""
        return [s for s in SegmenterRepository.sentenizer().tokenize(text)]

    @staticmethod
    def sentences_with_spans(text: str) -> list[tuple[str, int, int]]:
        """Split `text` into sentences and keep the span of each one."""
        return [(text[a:b], a, b) for a, b in SegmenterRepository.sentenizer().span_tokenize(text)]

    @staticmethod
    def tokens(text: str) -> list[Span]:
        """Tokenize `text` and return `(text, start, end)` for every token."""
        return SegmenterRepository.tokenizer().tokenize2(text)

    @staticmethod
    def tokenize(text: str) -> list[str]:
        """Tokenize `text` into its words."""
        return [t for t, _, _ in SegmenterRepository.tokens(text)]

    @staticmethod
    def sentences_of_tokens(text: str) -> list[list[Span]]:
        """Split `text` into sentences, then each sentence into tokens with spans inside that sentence."""
        return [SegmenterRepository.tokens(sentence) for sentence in SegmenterRepository.sentences(text)]
