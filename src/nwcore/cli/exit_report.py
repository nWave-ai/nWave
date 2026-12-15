"""The exit report of one verb call: its exit code, the text it prints to standard output and the text it prints to standard
error. A refusal's error text is three labelled lines, WHAT, WHY and HOW, each kept verbatim.

Capability limit, declared: a refusal is carried by stderr; when stderr cannot be written it moves to stdout (nwcore.cli.entry).
When neither stream can be written the message cannot be carried by the process at all, and the exit code is still returned.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.cli.refusal import refusal_text


@dataclass(frozen=True)
class ExitReport:
    code: int
    stdout: str = ""
    stderr: str = ""

    @classmethod
    def ok(cls, stdout: str) -> ExitReport:
        return cls(code=0, stdout=stdout)

    @classmethod
    def refusal(
        cls,
        what: str,
        why: str,
        how: str,
        *,
        code: int = 1,
        refusal_id: str | None = None,
    ) -> ExitReport:
        return cls(
            code=code, stderr=refusal_text(what, why, how, refusal_id=refusal_id)
        )
