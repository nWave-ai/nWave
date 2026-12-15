"""The argument part of the record verb: the step id, the submission and the two reserved options, read from the command-line
tokens as plain values. The shell resolves the workspace folder and the root, admits them, and runs the record.

Nothing is read here: no environment variable, file, clock or process.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.admission import BlindParse


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwcore.admission import Submission


RESERVED = ("workspace", "root")


@dataclass(frozen=True)
class RecordEntry:
    step: str | None
    submission: Submission
    workspace: str | None
    root: str | None


def record_entry(tokens: Sequence[str]) -> RecordEntry:
    """The record entry of one call: the first token is the step id when it is not an option, the reserved options are kept apart from the fields."""
    arguments = BlindParse(list(tokens), reserved=RESERVED)
    return RecordEntry(
        step=arguments.step,
        submission=arguments.submission,
        workspace=arguments.reserved.get("workspace"),
        root=arguments.reserved.get("root"),
    )
