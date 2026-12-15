"""One case: the argument vector, the standard input and the input tree a run starts from."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.domain.equivalence.finding import Finding


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwcore.domain.equivalence.input_file import InputFile


@dataclass(frozen=True)
class Case:
    argv: tuple[str, ...]
    stdin: bytes
    files: tuple[InputFile, ...]


def build_case(
    argv: Sequence[str], stdin: bytes, files: Sequence[InputFile]
) -> Case | Finding:
    repeated = sorted(
        path for path, count in Counter(f.path for f in files).items() if count > 1
    )
    if repeated:
        return Finding(
            what=f"the input tree lists these paths more than once: {repeated}",
            why="two files at one path have no single content to write",
            how="give each input file its own path",
        )
    ordered = tuple(sorted(files, key=lambda item: item.path))
    return Case(tuple(argv), stdin, ordered)
