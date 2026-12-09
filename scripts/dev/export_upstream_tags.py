"""Write the output of pyriksprot_tagger for a text file, so Retriever's tagging can be compared with it.

Run this with the Python of the pyriksprot_tagger environment, not Retriever's. It imports the upstream
modules when a mode runs and writes only to the file given with `--output`.

Modes:
    single     the production path: the whole text is tagged as one sentence. One `token<TAB>lemma<TAB>pos<TAB>xpos`
               line per token.
    sentences  the upstream sentence splitter is on. A blank line marks each sentence boundary.
    dehyphen   the upstream dehyphenator's text, using an empty state folder and the given word frequencies.
"""

import argparse
import importlib
import sys
import tempfile
from pathlib import Path
from typing import Any

PREPROCESSORS = "dedent,strip"
SENTENCE_MARKER = "--SENTENCE--"


def _rows(tagged: dict[str, Any], blank_at_sentence_marker: bool) -> list[str]:
    """Return one TSV line per token, with a blank line in place of each sentence marker row when asked."""
    lines: list[str] = []
    for token, lemma, pos, xpos in zip(tagged["token"], tagged["lemma"], tagged["pos"], tagged["xpos"]):
        if token == SENTENCE_MARKER:
            if blank_at_sentence_marker:
                lines.append("")
            continue
        lines.append(f"{token}\t{lemma}\t{pos}\t{xpos}")
    return lines


def tag_single(text: str, stanza_datadir: str) -> list[str]:
    """Tag `text` through the upstream factory, which treats the whole text as one sentence."""
    module = importlib.import_module("pyriksprot_tagger.taggers.stanza_tagger")
    factory = module.StanzaTaggerFactory.factory(stanza_datadir=stanza_datadir, preprocessors=PREPROCESSORS, use_gpu=False)
    tagger = factory.create()
    return _rows(tagger.tag(text)[0], blank_at_sentence_marker=False)


def tag_sentences(text: str, stanza_datadir: str) -> list[str]:
    """Tag `text` with the upstream sentence splitter on, and mark each sentence end with a blank line."""
    module = importlib.import_module("pyriksprot_tagger.taggers.stanza_tagger")
    tagger = module.StanzaTagger(
        stanza_datadir=stanza_datadir,
        tokenize_no_ssplit=False,
        preprocessors=PREPROCESSORS,
        use_gpu=False,
    )
    return _rows(tagger.tag(text)[0], blank_at_sentence_marker=True)


def dehyphenate(text: str, word_frequencies: str) -> list[str]:
    """Dehyphenate `text` with the upstream dehyphenator and an empty state folder."""
    module = importlib.import_module("pyriksprot.dehyphenation.swe_dehyphen")
    with tempfile.TemporaryDirectory() as empty_folder:
        dehyphenator = module.SwedishDehyphenator(data_folder=empty_folder, word_frequencies=word_frequencies)
        return [dehyphenator.dehyphen_text(text)]


def main(argv: list[str] | None = None) -> int:
    """Run one mode and write its lines to `--output`."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["single", "sentences", "dehyphen"], required=True)
    parser.add_argument("--input", required=True, help="Text file to process.")
    parser.add_argument("--output", required=True, help="File to write.")
    parser.add_argument("--stanza-datadir", help="Stanza model folder (single and sentences).")
    parser.add_argument("--word-frequencies", help="Word frequency pickle (dehyphen).")
    args = parser.parse_args(argv)

    text = Path(args.input).read_text(encoding="utf-8")
    if args.mode == "dehyphen":
        if not args.word_frequencies:
            parser.error("--word-frequencies is required for --mode dehyphen")
        lines = dehyphenate(text, args.word_frequencies)
    else:
        if not args.stanza_datadir:
            parser.error("--stanza-datadir is required for --mode single and --mode sentences")
        lines = (tag_single if args.mode == "single" else tag_sentences)(text, args.stanza_datadir)

    Path(args.output).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
