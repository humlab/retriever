"""Dehyphenate Swedish text using the method in https://aclanthology.org/2020.parlaclarin-1.2/."""

from __future__ import annotations

import gzip
import pickle
import re
import unicodedata
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path

from loguru import logger


class ParagraphMergeStrategy(IntEnum):
    """Choose whether dehyphenated paragraphs retain their original separators."""

    DoNotMerge = 0
    MergeIfWordsOnlySeparatedByTwoNewlines = 1
    MergeAll = 2


class WhitelistReason(IntEnum):
    """Record why a form was added to the dehyphenation whitelist."""

    Undefined = 0
    HyphenatedCompound = 1
    Frequency = 2
    UnknownParts = 3


@dataclass
class DehyphenationReport:
    """Count dashed forms found, resolved, left unchanged, and added to the whitelist."""

    detected: int = 0
    resolved: int = 0
    left_dashed: int = 0
    whitelist_added: int = 0

    @property
    def summary(self) -> str:
        """Return the report counts as a short summary."""
        return (
            f"{self.detected} dashed forms: {self.resolved} resolved, {self.left_dashed} left dashed, "
            f"{self.whitelist_added} added to the whitelist"
        )

    def __str__(self) -> str:
        """Return the report summary."""
        return self.summary


def store_dict(dictionary: dict[str, int], filename: str | Path) -> None:
    """Write a string-to-integer dictionary to a pickle file."""
    with open(filename, "wb") as file:
        pickle.dump(dictionary, file, protocol=pickle.HIGHEST_PROTOCOL)


def _is_word_character(character: str) -> bool:
    """Return whether a character is alphanumeric or a Unicode combining mark."""
    return character.isalnum() or unicodedata.category(character).startswith("M")


def _normalise_form(form: str) -> str:
    """Return an NFC-normalized, case-folded form with spaces after hyphens removed."""
    return unicodedata.normalize("NFC", re.sub(r"-[ \t]*", "-", form)).casefold()


def _reflow(paragraph: str) -> str:
    """Collapse all whitespace in a paragraph to single spaces."""
    return " ".join(paragraph.split())


_PARAGRAPH_BREAK = re.compile(r"\n[ \t]*\n(?:[ \t]*\n)*")
_CONJUNCTIONS = frozenset(
    {
        "och",
        "eller",
        "som",
        "men",
        "samt",
        "till",
        "respektive",
        "än",
        "utan",
        "såväl",
        "og",
        "und",
        "kontra",
        "framför",
        "liksom",
        "snart",
        "inklusive",
        "o",
    }
)


def _candidates(text: str) -> Iterator[tuple[int, int, str]]:
    """Yield spans and text for hyphenated word-break candidates.

    Each tuple contains the start offset, exclusive end offset, and original form.
    Candidates may have spaces or tabs after the hyphen; conjunctions are excluded.
    """
    position = 0
    while position < len(text):
        if not _is_word_character(text[position]):
            position += 1
            continue

        start = position
        while position < len(text) and _is_word_character(text[position]):
            position += 1
        if position + 1 >= len(text) or text[position] != "-" or text[position + 1] not in " \t":
            continue
        right_start = position + 1
        while right_start < len(text) and text[right_start] in " \t":
            right_start += 1
        right_end = right_start
        while right_end < len(text) and _is_word_character(text[right_end]):
            right_end += 1
        if right_end > right_start and text[right_start:right_end].casefold() not in _CONJUNCTIONS:
            yield start, right_end, text[start:right_end]
            position = right_end


def find_dashed_words(text: str) -> list[str]:
    """Find dashed forms in text after normalizing line endings and reflowing paragraphs."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    words: list[str] = []
    for paragraph in _PARAGRAPH_BREAK.split(text):
        for _, _, form in _candidates(_reflow(paragraph)):
            words.append(form)
    return words


def _is_obvious_compound(form: str) -> bool:
    """Return whether a form matches a compound pattern that should retain its hyphen.

    Recognized patterns include an uppercase prefix and lowercase word, two title-cased
    parts, a decimal prefix, or the prefix ``icke``.
    """
    left, right = form.split("-", maxsplit=1)
    return (
        (left.isalpha() and left.isupper() and right.isalpha() and right.islower())
        or (left.istitle() and right.istitle())
        or (left.isdecimal() and right.isalpha())
        or (left.casefold() == "icke" and right.isalpha())
    )


def _load_string_set(path: Path) -> set[str]:
    """Load non-empty lines from a gzipped text file, or return an empty set if it is missing."""
    if not path.exists():
        return set()
    with gzip.open(path, "rt", encoding="utf-8") as file:
        return {line.rstrip("\r\n") for line in file if line.rstrip("\r\n")}


def _load_integer_mapping(path: Path) -> dict[str, int]:
    """Load a pickled string-to-integer mapping.

    Raises:
        ValueError: If the pickled value is not a mapping of strings to integers.
    """
    with path.open("rb") as file:
        value: object = pickle.load(file)
    if not isinstance(value, Mapping) or any(not isinstance(key, str) or type(count) is not int for key, count in value.items()):
        raise ValueError(f"Expected a string-to-integer mapping in {path}")
    return dict(value)


class SwedishDehyphenator:
    """Resolve Swedish word-break hyphens using a whitelist and optional word frequencies."""

    def __init__(
        self,
        data_folder: str = ".",
        word_frequencies: Mapping[str, int] | str | None = None,
        paragraph_merge_strategy: ParagraphMergeStrategy = ParagraphMergeStrategy.DoNotMerge,
    ) -> None:
        """Load dehyphenation data and initialize the report and frequency tables.

        Args:
            data_folder: Directory containing the whitelist and unresolved-form data.
            word_frequencies: A frequency mapping, a pickle path, or ``None`` to load the
                default frequency file from ``data_folder`` when it exists.
            paragraph_merge_strategy: Rule for joining paragraphs in the output.

        Raises:
            TypeError: If ``paragraph_merge_strategy`` is not a ``ParagraphMergeStrategy``.
            ValueError: If a frequency mapping contains invalid keys or counts.
        """
        if not isinstance(paragraph_merge_strategy, ParagraphMergeStrategy):
            raise TypeError("Invalid paragraph merge strategy")
        self.data_folder = data_folder or "."
        data_path = Path(self.data_folder)
        self.paragraph_merge_strategy = paragraph_merge_strategy
        self.report = DehyphenationReport()
        self.whitelist = {_normalise_form(item) for item in _load_string_set(data_path / "dehyphen_whitelist.txt.gz")}
        self.unresolved = _load_string_set(data_path / "dehyphen_unresolved.txt.gz")
        self._unresolved_keys = {_normalise_form(item) for item in self.unresolved}

        log_path = data_path / "dehyphen_whitelist_log.pkl"
        self.whitelist_log = _load_integer_mapping(log_path) if log_path.exists() else {}

        if isinstance(word_frequencies, Mapping):
            frequencies = word_frequencies
        else:
            frequency_path = Path(word_frequencies) if word_frequencies is not None else data_path / "word-frequencies.pkl"
            if frequency_path.exists():
                frequencies = _load_integer_mapping(frequency_path)
            else:
                logger.warning("dehyphen: no word frequencies at {}; using rules and the whitelist", frequency_path)
                frequencies = {}
        self.word_frequencies: dict[str, int] = {}
        for form, count in frequencies.items():
            if not isinstance(form, str) or type(count) is not int or count < 0:
                raise ValueError("Word frequencies must map strings to non-negative integers")
            key = unicodedata.normalize("NFC", form).casefold()
            self.word_frequencies[key] = self.word_frequencies.get(key, 0) + count

    def is_whitelisted(self, word: str) -> bool:
        """Return whether a normalized form is in the whitelist."""
        return _normalise_form(word) in self.whitelist

    def add_to_whitelist(self, word: str, reason_code: WhitelistReason = WhitelistReason.Undefined) -> str:
        """Add a form to the whitelist and remove matching unresolved forms.

        The original spelling is returned. The reason code is stored with that spelling
        in the whitelist log.
        """
        key = _normalise_form(word)
        self.whitelist.add(key)
        self.whitelist_log[word] = int(reason_code)
        self._unresolved_keys = {_normalise_form(item) for item in self.unresolved}
        for unresolved_key in tuple(self._unresolved_keys):
            if unresolved_key.replace("-", "") == key.replace("-", ""):
                self._remove_unresolved(unresolved_key)
        return word

    def _remove_unresolved(self, key: str) -> None:
        """Remove unresolved forms whose normalized spelling matches ``key``."""
        if key in self._unresolved_keys:
            self.unresolved.difference_update({item for item in self.unresolved if _normalise_form(item) == key})
            self._unresolved_keys.remove(key)

    def _resolve(self, form: str) -> str:
        """Choose whether to join or retain a candidate's hyphen.

        The whitelist and obvious-compound rules take precedence over word frequencies.
        Forms with no decisive rule are recorded as unresolved and returned unchanged.
        The report, whitelist, and unresolved-form set are updated as decisions are made.
        """
        self.report.detected += 1
        compact = re.sub(r"-[ \t]*", "-", form)
        key = _normalise_form(compact)
        joined = compact.replace("-", "")
        joined_key = _normalise_form(joined)
        decision: str | None
        if joined_key in self.whitelist:
            decision = "joined"
        elif key in self.whitelist or _is_obvious_compound(compact):
            decision = "dashed"
        else:
            decision = None
            joined_frequency = self.word_frequencies.get(joined_key, 0)
            dashed_frequency = self.word_frequencies.get(key, 0)
            if joined_frequency > dashed_frequency:
                decision = "joined"
            elif dashed_frequency > joined_frequency:
                decision = "dashed"

        if decision is None:
            if key not in self._unresolved_keys:
                self.unresolved.add(form)
                self._unresolved_keys.add(key)
            self.report.left_dashed += 1
            return form

        self._remove_unresolved(key)
        self.report.resolved += 1
        selected = joined if decision == "joined" else compact
        selected_key = _normalise_form(selected)
        if selected_key not in self.whitelist:
            self.whitelist.add(selected_key)
            self.report.whitelist_added += 1
            reason = (
                WhitelistReason.HyphenatedCompound if decision == "dashed" and _is_obvious_compound(compact) else WhitelistReason.Frequency
            )
            self.whitelist_log[selected] = int(reason)
        return selected

    def _dehyphen_paragraph(self, paragraph: str) -> str:
        """Reflow one paragraph and resolve each dashed word-break candidate."""
        paragraph = _reflow(paragraph)
        output: list[str] = []
        previous_end = 0
        for start, end, form in _candidates(paragraph):
            output.append(paragraph[previous_end:start])
            output.append(self._resolve(form))
            previous_end = end
        output.append(paragraph[previous_end:])
        return "".join(output)

    def dehyphen_text(self, text: str) -> str:
        """Dehyphenate text and apply the configured paragraph merge strategy.

        Line endings are normalized before processing. Paragraph separators are kept
        unless the selected strategy merges them into spaces.
        """
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        pieces = _PARAGRAPH_BREAK.split(text)
        paragraphs = [self._dehyphen_paragraph(paragraph) for paragraph in pieces]
        separators = _PARAGRAPH_BREAK.findall(text)
        result = [paragraphs[0]]
        for index, separator in enumerate(separators):
            left = pieces[index]
            right = pieces[index + 1]
            merge_words = (
                self.paragraph_merge_strategy is ParagraphMergeStrategy.MergeIfWordsOnlySeparatedByTwoNewlines
                and separator == "\n\n"
                and bool(left)
                and bool(right)
                and _is_word_character(left[-1])
                and _is_word_character(right[0])
            )
            if self.paragraph_merge_strategy is ParagraphMergeStrategy.MergeAll or merge_words:
                result.append(" ")
            else:
                result.append(separator)
            result.append(paragraphs[index + 1])
        return "".join(result)

    def flush(self) -> None:
        """Write the whitelist, unresolved forms, and whitelist log to ``data_folder``."""
        data_path = Path(self.data_folder)
        data_path.mkdir(parents=True, exist_ok=True)
        for filename, values in (
            ("dehyphen_whitelist.txt.gz", self.whitelist),
            ("dehyphen_unresolved.txt.gz", self.unresolved),
        ):
            with gzip.open(data_path / filename, "wt", encoding="utf-8") as file:
                for value in sorted(values):
                    file.write(value + "\n")
        store_dict(self.whitelist_log, data_path / "dehyphen_whitelist_log.pkl")
