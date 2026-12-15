"""The verb port: what a tool answers the shell for the requests of a call. The verb runner yields each request as a value; the
shell performs the request through this port, or prints or runs it itself, and sends the answer back to the runner.

A parsed arguments value, a run identity and a workspace state are the tool's own values: the runner passes them back unread,
so the port types them as objects. Every method may perform the effects its tool needs; the runner performs none.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from nwcore.domain.flow.reported_refusal import ReportedRefusal
    from nwcore.domain.flow.verb_call import VerbCall
    from nwcore.domain.flow.verb_route import Row


class VerbCorePort(Protocol):
    def special_route(self, argv: Sequence[str]) -> Callable[[], int] | None: ...

    def parse(self, argv: Sequence[str]) -> VerbCall: ...

    def bind_run(self, arguments: object) -> object: ...

    def rows(self, stage: str, context: object) -> Sequence[Row]: ...

    def enter_workspace(self, identity: object, arguments: object) -> object: ...

    def fallback_text(self, state: object) -> str: ...

    def refusal_report(self, error: Exception) -> ReportedRefusal: ...
