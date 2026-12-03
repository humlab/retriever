"""Choose how much the command-line tools report, on the terminal and in `run.log`.

Loguru adds a stderr handler that logs every level and offers no way to change its level, so a tool
replaces it with one at the level the user asked for.
"""

import sys

from loguru import logger

# A run keeps quiet unless asked: each -v moves one step up this list.
VERBOSITY_LEVELS: tuple[str, ...] = ("WARNING", "INFO", "DEBUG", "TRACE")
CONSOLE_FORMAT: str = "<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>"


def resolve_log_level(verbose: int) -> str:
    """Turn the number of -v flags into a log level.

    Args:
        verbose (int): How many times -v was given.

    Returns:
        str: WARNING without a flag, then INFO, DEBUG and TRACE, one step per flag; further flags stay at TRACE.
    """
    step: int = min(max(verbose, 0), len(VERBOSITY_LEVELS) - 1)
    return VERBOSITY_LEVELS[step]


def add_console_handler(level: str) -> int:
    """Add the handler the terminal shows, and hand back its id.

    Args:
        level (str): The lowest level the terminal shows.

    Returns:
        int: The id of the handler that was added.
    """
    # loguru adds a stderr handler that logs every level and offers no way to change its level, so it goes.
    # A second run in the same process finds it already gone, which leaves nothing to replace.
    try:
        logger.remove(0)
    except ValueError:
        pass

    return logger.add(sys.stderr, level=level, format=CONSOLE_FORMAT)
