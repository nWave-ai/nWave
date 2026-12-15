"""Drift between a source template tree and its installed copy, as a pure function.

Both sides arrive as listings: relative POSIX path to content digest. The templates
plugin reads the files and computes the digests; nothing in this module touches the
filesystem.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class TemplateDrift:
    """One source file the installed tree lacks, or holds with different bytes."""

    path: str
    reason: Literal["missing", "differs"]


def compare_template_listings(
    source: Mapping[str, str], installed: Mapping[str, str]
) -> tuple[TemplateDrift, ...]:
    """Every source file the installed listing lacks or holds with other bytes, sorted by path.

    Installed files the source does not ship belong to the user and are not drift.
    """
    return tuple(
        TemplateDrift(path, "missing" if path not in installed else "differs")
        for path in sorted(source)
        if installed.get(path) != source[path]
    )
