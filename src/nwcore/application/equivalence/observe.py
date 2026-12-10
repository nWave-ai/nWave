"""Runs one subject on one case through the run port and masks what it showed, with the declared masks for its root."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.equivalence.declared_masks import declared_masks
from nwcore.domain.equivalence.difference import Difference
from nwcore.domain.equivalence.finding import Finding
from nwcore.domain.equivalence.mask_observation import mask_observation
from nwcore.domain.equivalence.observed import Observed
from nwcore.ports.run_unavailable import RunUnavailable


if TYPE_CHECKING:
    from nwcore.domain.equivalence.case import Case
    from nwcore.ports.in_process_run_port import InProcessRunPort
    from nwcore.ports.subject import Subject


def observe(
    port: InProcessRunPort, subject: Subject, case: Case, label: str
) -> Observed | Difference:
    run = port.run(subject, case)
    if isinstance(run, RunUnavailable):
        return Difference(
            "run",
            Finding(
                what=f"the {label} side could not run the case: {run.reason}",
                why="a comparison needs an observation from both sides, and a side that did not run has none",
                how="fix the input or the environment the reason names, then run again",
            ),
        )
    masks = declared_masks(run.root)
    return Observed(
        tuple(mask.name for mask in masks),
        mask_observation(run.observation, masks),
    )
