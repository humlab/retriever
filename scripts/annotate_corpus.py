"""Command line for the annotation pipeline in `src/pipeline.py`.

The work lives in the library module; this file parses the options, sets up logging, and hands the run
to `annotate_corpus`. Each run gets its own folder under `--output-folder`, holding the VRT files,
`vrt_index.csv` and `run.log`.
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
from pipeline import annotate_corpus  # noqa: E402
from tagging import StanzaTagger  # noqa: E402

VRT_FOLDER = "data/vrt"  # one subfolder per run
DEHYPHEN_FOLDER = "data/dehyphen"  # word frequencies, whitelist and unresolved forms


def main(  # noqa: PLR0913, PLR0917 - these are the options of the command line, not parameters to split up
    source: str,
    output_folder: str = VRT_FOLDER,
    stanza_datadir: str | None = None,
    dehyphen_folder: str = DEHYPHEN_FOLDER,
    word_frequencies: str | None = None,
    dehyphen: bool = True,
    limit: int | None = None,
    verbose: Annotated[int, typer.Option("-v", "--verbose", count=True, help="Say more: -v for progress, -vv for detail.")] = 0,
) -> None:
    """Annotate a corpus folder or zip and write one VRT file per document.

    Args:
        source (str): Folder of `.txt` documents, or the zip the corpus builder writes with `--zip-output`.
        output_folder (str, optional): Where to write the run. Defaults to `data/vrt`.
        stanza_datadir (str | None, optional): Stanza model folder. Falls back to `STANZA_DATADIR`.
        dehyphen_folder (str, optional): Folder with the word frequencies and the whitelist. Defaults to
            `data/dehyphen`.
        word_frequencies (str | None, optional): Word frequency file. Defaults to `word-frequencies.pkl` in
            `dehyphen_folder`.
        dehyphen (bool, optional): Dehyphenate each body before tokenizing. Pass `--no-dehyphen` to annotate the
            raw text. Defaults to True.
        limit (int | None, optional): Annotate only the first N documents. Defaults to None.
        verbose (int, optional): How many -v flags were given. Defaults to 0.
    """
    level: str = resolve_log_level(verbose)
    run: str = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    run_folder = Path(output_folder) / run

    console_id: int = add_console_handler(level)
    handler_id: int = logger.add(run_folder / "run.log", level=level, encoding="utf8", mode="w")
    try:
        dehyphenator: SwedishDehyphenator | None = None
        if dehyphen:
            Path(dehyphen_folder).mkdir(parents=True, exist_ok=True)
            dehyphenator = SwedishDehyphenator(data_folder=dehyphen_folder, word_frequencies=word_frequencies)

        tagger = StanzaTagger(stanza_datadir=stanza_datadir)
        frame = annotate_corpus(source, run_folder, tagger, dehyphenator=dehyphenator, limit=limit)

        if dehyphenator is not None:
            dehyphenator.flush()
            logger.info(f"dehyphen: {dehyphenator.report}")

        logger.info(f"Run summary: {len(frame)} documents, {int(frame.num_tokens.sum())} tokens written to {run_folder}")
    finally:
        logger.remove(handler_id)
        logger.remove(console_id)


def cli() -> None:
    """Command line entry point, see main() for the arguments."""
    typer.run(main)


if __name__ == "__main__":  # pragma: no cover
    cli()
