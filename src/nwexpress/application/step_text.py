"""The step text of nwexpress: the projection of one step of a workflow mode, and the lines that describe the step.

The projection is nwcore's; a step it refuses is raised as a Refusal with the refusal's WHAT, WHY and HOW. The description is
the text `next` prints for a ready step and `record --help` prints for a named step: the head and API lines, the skills to read
before the step, the field block, and the request sentences when the step maps them.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.skill_file import skill_file


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.mode import Mode, StepSpec
    from nwcore.params import StepParams
    from nwcore.result.outcome import Refused
    from nwexpress.domain.request_sentences import RequestSentences


def step_params(mode: Mode, step_id: str) -> StepParams:
    """The nwcore projection of one step of a workflow mode read once by the caller; a step it refuses is raised as a Refusal."""
    from nwcore.params import params
    from nwcore.result.outcome import Refused

    projected = params(mode, step_id, None)
    if isinstance(projected, Refused):
        raise refusal_of(projected)
    return projected.value


def refusal_of(refused: Refused) -> Refusal:
    first = refused.refusal.first
    return Refusal(
        refusal_id=RefusalId.PART_INVALID,
        what=first.what,
        why=first.why,
        how=first.how,
    )


def describe_step(
    projection: StepParams,
    step: StepSpec,
    sentences: RequestSentences | None,
    skills_root: Path | None,
) -> str:
    lines = [*projection.head_lines, *projection.api_lines]
    if skills_root is not None:
        lines += skill_lines(step, skills_root)
    lines += projection.field_block
    if sentences is not None and projection.maps_sentences:
        lines.append("request sentences:")
        lines += [f"  {line}" for line in sentences.to_values()]
    return "\n".join(lines)


def skill_lines(step: StepSpec, skills_root: Path) -> list[str]:
    if not step.skills:
        return []
    return ["read before this step:"] + [
        f"  - {skill}: {skill_file(skills_root, skill)}" for skill in step.skills
    ]
