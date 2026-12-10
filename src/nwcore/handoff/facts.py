"""The handoff of a mode as facts: each parameter value under its tag name, and the number of accepted records of each step.

A record leaves every earlier fact and every other revision unchanged, adds the step's entry values and raises that step's
revision by one. The value holds no sequence number, timestamp, step log or history: the journal of the legacy engine is
the only history, and it is not part of this value.

Pure: the codec works on text the caller reads and writes. Only the keys facts and revisions are accepted.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from nwcore.result.checks import checked, refuse
from nwcore.result.defect import Defect


if TYPE_CHECKING:
    from nwcore.result.outcome import Built, Refused


KEYS = ("facts", "revisions")


@dataclass(frozen=True)
class Facts:
    values: dict[str, Any] = field(default_factory=dict)
    revisions: dict[str, int] = field(default_factory=dict)

    @classmethod
    def empty(cls) -> Facts:
        return cls({}, {})

    def record(self, step_id: str, values: dict[str, Any]) -> Facts:
        return Facts(
            {**self.values, **values},
            {**self.revisions, step_id: self.revisions.get(step_id, 0) + 1},
        )

    def to_json(self) -> str:
        document = {"facts": self.values, "revisions": self.revisions}
        return json.dumps(document, indent=2, sort_keys=True) + "\n"

    @classmethod
    def from_json(cls, text: str) -> Built[Facts] | Refused:
        try:
            document = json.loads(text)
        except json.JSONDecodeError as error:
            return refuse(
                f"the handoff is not JSON: {error.msg}",
                "the handoff is the one file every verb reads, and a file that is not its JSON holds no facts",
                "restore the handoff from the last record, or initialise a new workspace",
            )
        if not isinstance(document, dict) or tuple(sorted(document)) != tuple(
            sorted(KEYS)
        ):
            return refuse(
                "the handoff does not hold exactly the keys facts and revisions",
                "the handoff holds facts only, so any other key is a history or a log the second mode does not keep",
                "remove the other keys, leaving facts and revisions",
            )
        facts, revisions = document["facts"], document["revisions"]
        defects = []
        if not isinstance(facts, dict) or not all(
            _is_value(value) for value in facts.values()
        ):
            defects.append(
                Defect(
                    what="the handoff's facts hold a value that is not text or a list of text",
                    why="each fact is one parameter value",
                    how="write each value as text",
                    origin="facts",
                )
            )
        if not isinstance(revisions, dict) or not all(
            _is_count(count) for count in revisions.values()
        ):
            defects.append(
                Defect(
                    what="the handoff's revisions hold a count that is not a whole number",
                    why="a revision is the number of accepted records of a step",
                    how="write each count as a whole number",
                    origin="revisions",
                )
            )
        return checked(
            cls(dict(facts), dict(revisions)) if not defects else None, defects
        )


def _is_value(value: object) -> bool:
    return isinstance(value, str) or (
        isinstance(value, list) and all(isinstance(item, str) for item in value)
    )


def _is_count(count: object) -> bool:
    return isinstance(count, int) and not isinstance(count, bool)
