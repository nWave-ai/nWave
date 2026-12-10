"""A command line that does not match its grammar: the message argparse gives, and the defects a tool attaches to it."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.result.defect import Defect


class UsageError(ValueError):
    def __init__(self, message: str = "", *, defects: tuple[Defect, ...] = ()) -> None:
        super().__init__(message)
        self.defects = defects
