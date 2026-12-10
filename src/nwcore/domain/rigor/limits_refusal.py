"""The one refusal of a missing or damaged limits catalog, written once for every command that reads it."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.rigor.plain_text import PlainText
from nwcore.result.checks import refuse


if TYPE_CHECKING:
    from nwcore.result.outcome import Refused


CATALOG_NAME = "nwcore/rigor/limits.json"
WHY = (
    "every review and examine limit is read from that file, and no default number or "
    "level stands in for a missing or damaged one."
)
HOW = (
    "restore nwcore/rigor/limits.json from the repository, or reinstall nWave, then run "
    "the command again."
)


class LimitsRefusal:
    """The refusal of the catalog: the file is missing, or what is wrong with it; the why and how are shared."""

    @staticmethod
    def missing() -> Refused:
        return refuse(f"the limits catalog {CATALOG_NAME} is missing", WHY, HOW)

    @staticmethod
    def damaged(reason: object) -> Refused:
        return refuse(
            f"the limits catalog {CATALOG_NAME} is damaged: {PlainText.of(reason)}",
            WHY,
            HOW,
        )
