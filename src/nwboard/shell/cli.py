"""The console entry of nwboard: the process arguments in, the exit status out. The verbs are in nwboard.board."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwboard.board import main as board_main


if TYPE_CHECKING:
    from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    return board_main(argv)
