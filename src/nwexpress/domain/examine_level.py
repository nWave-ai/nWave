"""The examine level a dynamic run fixes: its name, where the name came from, and what it stands for.

The level table is the catalog's, read through the nwcore examine readers; this module keeps no copy of it. The level
resolves project over global over the catalog default, like the Jev consent it mirrors. There is no clock. The section
of the prompt is read from the generated module configuration/wording_examine_level.py, whose source is
wording/examine_level.toml.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.examine.levels import examine_level_named
from nwcore.examine.resolve import resolved_examine_level
from nwexpress.configuration import wording_examine_level as words


if TYPE_CHECKING:
    from nwcore.domain.rigor.examine_limit import ExamineLimit
    from nwcore.examine.examine_level import ExamineLevel


PROJECT = "project"
GLOBAL = "global"
BUILT_IN = "built-in default"


@dataclass(frozen=True)
class Resolved:
    name: str
    source: str
    level: ExamineLevel

    def line(self) -> str:
        return self.level.line(self.source)

    def section(self) -> str:
        return words.DOCUMENT["section"]["text"].format(line=self.line())


def resolve(
    repository: str | None, global_: str | None, examine: ExamineLimit
) -> Resolved:
    """The level in effect with its source: project over global over the catalog default."""
    name, source = resolved_examine_level(examine, repository, global_)
    return Resolved(name, source, examine_level_named(examine, name))
