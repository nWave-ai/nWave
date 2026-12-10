"""Replays a golden case on the new subject and compares byte for byte, reporting the first difference or none."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.application.equivalence.observe import observe
from nwcore.domain.equivalence.difference import Difference
from nwcore.domain.equivalence.finding import Finding
from nwcore.domain.equivalence.first_difference import first_difference


if TYPE_CHECKING:
    from nwcore.domain.equivalence.golden_case import GoldenCase
    from nwcore.ports.in_process_run_port import InProcessRunPort
    from nwcore.ports.subject import Subject


def replay(
    port: InProcessRunPort, subject: Subject, golden: GoldenCase
) -> Difference | None:
    seen = observe(port, subject, golden.case, "replayed")
    if isinstance(seen, Difference):
        return seen
    if seen.masks != golden.masks:
        return Difference(
            "masks",
            Finding(
                what=f"the replay applies masks {list(seen.masks)} and the golden records {list(golden.masks)}",
                why="a golden holds masked text, so both sides must mask it the same way",
                how="restore the declared masks, or re-record the golden with them",
            ),
        )
    return first_difference(
        golden.observation,
        seen.observation,
        "recorded",
        "replayed",
    )
