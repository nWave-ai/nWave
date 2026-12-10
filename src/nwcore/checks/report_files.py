"""The closed report port: it removes a declared report before a run and reads it after the run, through one path under a root."""

from __future__ import annotations

from typing import TYPE_CHECKING, Generic, Protocol, TypeVar


if TYPE_CHECKING:
    from nwcore.checks.report_read import ReportRead


R = TypeVar("R")


class ReportFiles(Protocol, Generic[R]):
    def remove(self, root: str, declared: str) -> None: ...

    def read(self, root: str, declared: str) -> ReportRead[R]: ...
