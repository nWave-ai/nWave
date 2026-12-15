"""The length floors of the record: how many characters each kind of text must have, decided by the schema version.

Two profiles, read only for the copies runs hold. LEGACY is what a copy naming v12 declares, and it keeps those floors:
runs made by the release before the change hold such copies, so they must keep reading. NONE is what v13 and the shipped
schemas declare: no floor, only that each text is non-empty (a floor of 1). The profile is the one of the version the
schema names in its first line ("# nwexpress schema vN:"), so a later edit of the schema's content does not move it. A
schema that names no version this tool knows has no profile; the workspace reader refuses it.

Pure values: the reader that finds the schema file lives in the infrastructure layer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import ClassVar


_DECLARED_VERSION = re.compile(rb"\A# nwexpress schema ((?:refactor-|fix-)?v\d+):")


@dataclass(frozen=True)
class LengthFloors:
    conflict_text: int
    none_reason: int
    scenario_data: int
    not_testable_reason: int
    not_applicable_reason: int
    no_state_reason: int
    review_item: int

    LEGACY: ClassVar[LengthFloors]
    NONE: ClassVar[LengthFloors]

    @classmethod
    def declared_version(cls, content: bytes) -> str | None:
        """The version the schema bytes name in their first line (v14, refactor-v1), or None when the line names none."""
        match = _DECLARED_VERSION.match(content)
        return None if match is None else match.group(1).decode("ascii")

    @classmethod
    def declared_by(cls, content: bytes) -> LengthFloors | None:
        """The profile of the version the schema bytes name in their first line, or None when that version is not one this tool knows."""
        version = cls.declared_version(content)
        return None if version is None else _BY_VERSION.get(version)

    @classmethod
    def known_versions(cls) -> tuple[str, ...]:
        """The version names this tool knows, in the order they are declared."""
        return tuple(_BY_VERSION)


LengthFloors.LEGACY = LengthFloors(
    conflict_text=20,
    none_reason=20,
    scenario_data=15,
    not_testable_reason=15,
    not_applicable_reason=15,
    no_state_reason=30,
    review_item=20,
)
LengthFloors.NONE = LengthFloors(
    conflict_text=1,
    none_reason=1,
    scenario_data=1,
    not_testable_reason=1,
    not_applicable_reason=1,
    no_state_reason=1,
    review_item=1,
)
_BY_VERSION = {
    "v12": LengthFloors.LEGACY,
    "v13": LengthFloors.NONE,
    "refactor-v1": LengthFloors.NONE,
    "fix-v1": LengthFloors.NONE,
    "v14": LengthFloors.NONE,
}
