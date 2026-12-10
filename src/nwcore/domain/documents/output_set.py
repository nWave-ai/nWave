from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.paths.local_path import local_path


if TYPE_CHECKING:
    from nwcore.domain.documents.output import Output


@dataclass(frozen=True)
class OutputSet:
    outputs: tuple[Output, ...]

    def __post_init__(self):
        paths = tuple(output.path for output in self.outputs)
        if len(set(paths)) != len(paths) or any(not local_path(path) for path in paths):
            raise ValueError("OutputSet requires distinct repository-relative paths")
