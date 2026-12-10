"""Which unpassed chosen tests the trunk took out of the candidate, and which stay required.

A chosen test is taken out of the required set only when its declared file changed on the trunk after the base and the slice
did not touch that file. The declared file of each test is the one its equivalence record names ('TEST_ID = PATH'); a test
with no declared file is never taken out. A changed file counts only when its path equals the declared path exactly: no
stem, no suffix guess. A file both the slice and the trunk changed keeps the refusal, so the deviation table resolves it as
before. Pure: the git reads that produce the two file sets belong to the caller.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping


def module_of(path: str) -> str:
    """The name a test report gives the module of a file: its path without the suffix, with dots for separators."""
    return Path(path).with_suffix("").as_posix().replace("/", ".")


@dataclass(frozen=True)
class SplitUnpassed:
    """The unpassed chosen tests, split: excluded (trunk-only files), kept (still required), and the shared files that keep them."""

    excluded: tuple[str, ...]
    kept: tuple[str, ...]
    shared_files: tuple[str, ...]


def split_unpassed(
    unpassed: Iterable[str],
    declared: Mapping[str, str],
    trunk_changed: frozenset[str],
    slice_changed: frozenset[str],
) -> SplitUnpassed:
    excluded: list[str] = []
    kept: list[str] = []
    shared: list[str] = []
    for test_id in unpassed:
        path = declared.get(test_id)
        if path is None or path not in trunk_changed:
            kept.append(test_id)
        elif path in slice_changed:
            kept.append(test_id)
            shared.append(path)
        else:
            excluded.append(test_id)
    return SplitUnpassed(
        excluded=tuple(excluded),
        kept=tuple(kept),
        shared_files=tuple(dict.fromkeys(shared)),
    )
