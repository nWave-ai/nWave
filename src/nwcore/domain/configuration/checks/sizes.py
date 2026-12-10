"""The check of a size list: the sizes that get an examination, and the sizes reviewed per slice.

A list is non-empty, names each of S, M and L at most once, and keeps the order it was written in. Every reader of the two
keys goes through this check, so a list a project writes is refused here and nowhere else.
"""

from nwcore.result.checks import refuse
from nwcore.result.outcome import Built


SIZE_NAMES = ("S", "M", "L")
DEFAULT_HOW = ""
SIZE_HOW = 'Set {key} in {source} to a list of sizes such as ["M", "L"], or remove it to use the built-in default.'


def size_list(value: object, _limit: object = None):
    """The sizes the list names, in the order written: a non-empty list of S, M and L, each at most once."""
    if not isinstance(value, (list, tuple)) or not value:
        return refuse(
            "ConfigurationMalformed",
            "Expected a non-empty list of the sizes S, M and L.",
            SIZE_HOW,
        )
    for size in value:
        if not isinstance(size, str) or size not in SIZE_NAMES:
            return refuse(
                "ConfigurationMalformed",
                f"{size!r} is not a size. Expected S, M or L.",
                SIZE_HOW,
            )
    if len(set(value)) != len(value):
        repeated = next(size for size in value if list(value).count(size) > 1)
        return refuse(
            "ConfigurationMalformed",
            f"{repeated!r} is listed more than once. Expected each size once.",
            SIZE_HOW,
        )
    return Built(tuple(value))
