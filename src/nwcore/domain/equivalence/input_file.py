"""One file of a case's input tree: its relative path and its exact bytes."""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.domain.equivalence.finding import Finding
from nwcore.domain.equivalence.relative_path import relative_path_problem


@dataclass(frozen=True)
class InputFile:
    path: str
    data: bytes


def build_input_file(path: str, data: bytes) -> InputFile | Finding:
    problem = relative_path_problem(path)
    if problem is not None:
        return Finding(
            what=f"the input file path {path!r} is refused: {problem}",
            why="a case writes its files inside its own temporary root only",
            how="give a relative POSIX path such as 'dir/name.txt' with no empty, '.' or '..' part",
        )
    return InputFile(path, bytes(data))
