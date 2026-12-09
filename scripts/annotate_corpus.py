"""Command line for the annotation pipeline in `src/pipeline.py`.

The work lives in the library module; this file parses the options, sets up logging, and hands the run
to `annotate_corpus`. Each run gets its own folder under `--output-folder`, holding one folder per year with the
VRT files, `vrt_index.csv` and `run.log`. The files are structured VRT (`<text>` and `<s>` elements) unless
`--plain` is given.

Every run needs the corpus builder's `document_index.csv` (inside the source, or given with
`--document-index`). Its rows, in `document_id` order, decide which files are annotated. `run.log` keeps the
reconciliation, skip, fallback-tag, span-difference and dehyphenation lines at the default verbosity, and the
command exits with an error when any selected row has no VRT file.
"""

import sys
from datetime import datetime
from pathlib import Path
from typing import Annotated

import typer
from loguru import logger

# the shared modules sit next to this folder, so the script works from a checkout without an install
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from dehyphenation import SwedishDehyphenator  # noqa: E402
from logs import add_console_handler, resolve_log_level  # noqa: E402
from pipeline import annotate_corpus, load_document_index  # noqa: E402
from tagging import StanzaTagger  # noqa: E402

VRT_FOLDER = "data/vrt"  # one subfolder per run
DEHYPHEN_FOLDER = "data/dehyphen"  # word frequencies, whitelist and unresolved forms


def main(  # noqa: PLR0913, PLR0917 - these are the options of the command line, not parameters to split up
    source: str,
    output_folder: str = VRT_FOLDER,
    document_index: str | None = None,
    stanza_datadir: str | None = None,
    dehyphen_folder: str = DEHYPHEN_FOLDER,
    word_frequencies: str | None = None,
    dehyphen: bool = True,
    plain: bool = False,
    limit: int | None = None,
    verbose: Annotated[int, typer.Option("-v", "--verbose", count=True, help="Say more: -v for progress, -vv for detail.")] = 0,
) -> None:
    """Annotate a corpus folder or zip and write one VRT file per document.

    Args:
        source (str): Folder of `.txt` documents, or the zip the corpus builder writes with `--zip-output`.
        output_folder (str, optional): Where to write the run. Defaults to `data/vrt`.
        document_index (str | None, optional): The corpus builder's `document_index.csv`. Needed for a folder run, whose
            index is in `data/logs/<run>/`. Defaults to the index inside the source.
        stanza_datadir (str | None, optional): Stanza model folder. Falls back to `STANZA_DATADIR`.
        dehyphen_folder (str, optional): Folder with the word frequencies and the whitelist. Defaults to
            `data/dehyphen`.
        word_frequencies (str | None, optional): Word frequency file. Defaults to `word-frequencies.pkl` in
            `dehyphen_folder`.
        dehyphen (bool, optional): Dehyphenate each body before tokenizing. Pass `--no-dehyphen` to annotate the
            raw text. Defaults to True.
        plain (bool, optional): Write plain VRT, one token per line with no `<text>` or `<s>` elements. Defaults to False,
            which writes structured VRT.
        limit (int | None, optional): Annotate only the first N index rows. Defaults to None.
        verbose (int, optional): How many -v flags were given. Defaults to 0.
    """
    level: str = resolve_log_level(verbose)
    log_level: str = resolve_log_level(max(verbose, 1))  # run.log keeps the report without -v
    run: str = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    run_folder = Path(output_folder) / run

    console_id: int = add_console_handler(level)
    handler_id: int = logger.add(run_folder / "run.log", level=log_level, encoding="utf8", mode="w")
    try:
        try:
            index = load_document_index(source, document_index)  # before the models, so a bad index stops the run early
        except (FileNotFoundError, ValueError) as error:
            logger.error(str(error))  # puts the cause in run.log; the exception still ends the run
            raise

        dehyphenator: SwedishDehyphenator | None = None
        if dehyphen:
            Path(dehyphen_folder).mkdir(parents=True, exist_ok=True)
            dehyphenator = SwedishDehyphenator(data_folder=dehyphen_folder, word_frequencies=word_frequencies)

        tagger = StanzaTagger(stanza_datadir=stanza_datadir)
        try:
            frame, report = annotate_corpus(source, run_folder, tagger, index, dehyphenator=dehyphenator, limit=limit, plain=plain)
        finally:
            if dehyphenator is not None:
                dehyphenator.flush()

        fallbacks = tagger.fallbacks
        logger.info(f"Fallback tags: {fallbacks['lemma']} lemma, {fallbacks['pos']} pos, {fallbacks['xpos']} xpos")
        logger.info(f"dehyphen: {dehyphenator.report}" if dehyphenator is not None else "dehyphen: off")
        logger.info(f"VRT format: {'plain' if plain else 'structured'}")
        logger.info(f"Run summary: {len(frame)} documents, {int(frame.num_tokens.sum())} tokens written to {run_folder}")

        if report.skips:
            logger.error(f"{len(report.skips)} of {report.selected} selected rows have no VRT file; see the skipped lines above")
            raise typer.Exit(code=1)
    finally:
        logger.remove(handler_id)
        logger.remove(console_id)


def cli() -> None:
    """Command line entry point, see main() for the arguments."""
    typer.run(main)


if __name__ == "__main__":  # pragma: no cover
    cli()
