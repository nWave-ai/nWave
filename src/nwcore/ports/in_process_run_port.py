"""The in-process run port: it runs a subject on a case in this process, in a fresh temporary root, and returns what the run
showed. The root is removed before the port returns.

A run that cannot be set up is RunUnavailable with the operating system's reason; nothing is raised for it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from nwcore.domain.equivalence.case import Case
    from nwcore.domain.equivalence.execution import Execution
    from nwcore.ports.run_unavailable import RunUnavailable
    from nwcore.ports.subject import Subject


class InProcessRunPort(Protocol):
    def run(self, subject: Subject, case: Case) -> Execution | RunUnavailable: ...
