"""The checks of the folder keys: a folder the global configuration names as an absolute path (ADR-CORE-003 D1.5, P10).

A folder key has no default that depends on the working directory, so the value is an absolute path or it is refused: a
relative value would resolve against whichever folder a command happens to run in.
"""

from pathlib import PurePosixPath

from nwcore.result.checks import refuse
from nwcore.result.outcome import Built


DEFAULT_HOW = ""


def absolute_folder(value: object, _limit: object = None):
    if (
        not isinstance(value, str)
        or not value
        or "\x00" in value
        or not PurePosixPath(value).is_absolute()
    ):
        return refuse(
            "ConfigurationMalformed",
            "Expected a non-empty absolute folder path string.",
            "Set {key} to an absolute folder path such as /home/you/cache in {source}, or remove it to use the default.",
        )
    return Built(value)
