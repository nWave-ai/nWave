"""The frame of a brief document: its title line, its kit line, the revision label of a recorded step, the step headings, and
the single render point. The shell renders every express section and every step body and passes the lines in; this module
adds the frame lines and the line ends, in the order the callers give.
"""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwcore.domain.documents.brief_step import BriefStep


def revision_label(revision: int, stale_cause: str | None) -> str:
    label = f"revision {revision}"
    if stale_cause is not None:
        label += f", STALE: {stale_cause}"
    return label


def summary_document(
    title: str,
    kit: str,
    leading: Sequence[str],
    steps: Sequence[BriefStep],
) -> str:
    lines = [title, "", kit, "", *leading]
    for step in steps:
        lines += [
            f"## {step.seq}. {step.step_id}: {step.title} ({_label(step)})",
            "",
            *step.body,
            "",
        ]
    return document(lines)


def decisions_document(title: str, kit: str, steps: Sequence[BriefStep]) -> str:
    lines = [title, "", kit, ""]
    for step in steps:
        lines += [f"## {step.step_id} ({_label(step)})", "", *step.body, ""]
    return document(lines)


def step_document(
    title: str,
    kit: str,
    empty: Sequence[str],
    steps: Sequence[BriefStep],
) -> str:
    lines = [title, "", kit, "", *empty]
    for step in steps:
        lines += [
            f"## {step.step_id}: {step.title} ({_label(step)})",
            "",
            *step.body,
            "",
        ]
    return document(lines)


def trace_document(title: str, kit: str, body: Sequence[str]) -> str:
    return document([title, "", kit, "", *body])


def document(lines: Sequence[str]) -> str:
    """The single render point: no brief line ends in a blank, whatever a field carried into it."""
    return "\n".join(line.rstrip() for line in lines).rstrip() + "\n"


def _label(step: BriefStep) -> str:
    return revision_label(step.revision, step.stale_cause)
