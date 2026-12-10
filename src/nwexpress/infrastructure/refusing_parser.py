"""The nwexpress command-line parser: a usage error is a refusal with WHAT, WHY and HOW, not a bare exit.

The parsing and the refusing error are the nwcore base; this module gives the refusal its nwexpress words and its command line.
"""

from __future__ import annotations

from nwcore.cli.refusing_parser import RefusingParser as SharedRefusingParser
from nwexpress.application.how_line import HowLine
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


class RefusingParser(SharedRefusingParser):
    def refusal(self, message: str) -> Refusal:
        return Refusal(
            refusal_id=RefusalId.USAGE_INVALID,
            what=message,
            why="the command line does not match the nwexpress commands",
            how=HowLine().command("--help"),
        )
