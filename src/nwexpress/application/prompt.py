"""Binds the shipped dynamic template to one clone, workspace, request and the optional authority and baseline.

The template engine owns the binding: this module declares the prompt's inputs and appendices, passes the values and the
appended texts, and turns a refusal of the engine into the nwexpress Refusal. The choice of template, the consent and the
run mode are resolved by the command before this module is called.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.binding import Syntax
from nwcore.mode import RunMode
from nwcore.result.outcome import Built
from nwcore.template import Hole, HoleClass, declare, render
from nwexpress.application.interactive_protocol import (
    INTERACTIVE_PROTOCOL,
    PAUSE_INTERACTIVE_PROTOCOL,
)
from nwexpress.application.jev_protocol import section as jev_section
from nwexpress.application.template_refusal import refusal_from
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from pathlib import Path

    from nwexpress.domain.jev_consent import JevConsent


INPUTS = (
    "root",
    "feature",
    "workspace",
    "cli",
    "steps",
    "request",
    "authority",
    "baseline_failures",
)
REVIEW_APPENDIX = "review-rows"
JEV_APPENDIX = "jev-consent"
INTERACTIVE_APPENDIX = "interactive-protocol"
PAUSE_APPENDIX = "pause-protocol"
APPENDIX_IDS = (REVIEW_APPENDIX, JEV_APPENDIX, INTERACTIVE_APPENDIX, PAUSE_APPENDIX)


class Prompt:
    NO_AUTHORITY = "none given"
    NO_BASELINE = "none known"

    def __init__(self, template_path: Path, invocation: str) -> None:
        self._template_path = template_path
        self._invocation = invocation

    def render(  # noqa: PLR0913 - one keyword argument per prompt input, bound by the command by name
        self,
        *,
        root: Path,
        workspace: Path,
        steps: tuple[str, ...],
        request: str,
        authority: str | None,
        baseline: str | None,
        mode: str,
        consent: JevConsent,
        skill: Path,
        pauses: bool,
        review_rows: str | None = None,
    ) -> str:
        values = {
            "root": str(root),
            "feature": workspace.name,
            "workspace": str(workspace),
            "cli": self._invocation,
            "steps": steps,
            "request": request,
            "authority": self.NO_AUTHORITY if authority is None else authority,
            "baseline_failures": self.NO_BASELINE if baseline is None else baseline,
        }
        appendices = {JEV_APPENDIX: jev_section(consent, skill)}
        if review_rows is not None:
            appendices[REVIEW_APPENDIX] = review_rows
        if mode == RunMode.INTERACTIVE:
            if pauses:
                appendices[PAUSE_APPENDIX] = PAUSE_INTERACTIVE_PROTOCOL
            else:
                appendices[INTERACTIVE_APPENDIX] = INTERACTIVE_PROTOCOL
        template_text = self._read()
        outcome = render(self._declaration(), template_text, values, appendices)
        if isinstance(outcome, Built):
            return outcome.value
        raise refusal_from(outcome.defects, RefusalId.PART_INVALID)

    def _declaration(self):
        holes = tuple(Hole(name, HoleClass.INPUT) for name in INPUTS)
        outcome = declare(
            str(self._template_path), Syntax.DOUBLE_BRACE, holes, APPENDIX_IDS
        )
        if isinstance(outcome, Built):
            return outcome.value
        raise refusal_from(outcome.defects, RefusalId.HANDOFF_INVALID)

    def _read(self) -> str:
        try:
            return self._template_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            raise Refusal(
                refusal_id=RefusalId.INPUT_UNREADABLE,
                what=f"the prompt template {self._template_path} cannot be read: {error}",
                why="the prompt is this template bound to a workspace; without it there is nothing to print",
                how=f"restore {self._template_path} in the nwexpress checkout",
            ) from None
