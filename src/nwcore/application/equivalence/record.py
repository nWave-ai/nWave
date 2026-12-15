"""Records a case: runs the subject once and keeps the masked observation as the golden of that case."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.application.equivalence.observe import observe
from nwcore.domain.equivalence.difference import Difference
from nwcore.domain.equivalence.golden_case import GoldenCase


if TYPE_CHECKING:
    from nwcore.domain.equivalence.case import Case
    from nwcore.ports.in_process_run_port import InProcessRunPort
    from nwcore.ports.subject import Subject


def record(
    port: InProcessRunPort, subject: Subject, case: Case
) -> GoldenCase | Difference:
    seen = observe(port, subject, case, "recorded")
    if isinstance(seen, Difference):
        return seen
    return GoldenCase(case, seen.masks, seen.observation)
