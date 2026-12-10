"""The decision to record an epic: a valid, unused id, a description and a goal, all non-empty.

Every defect is reported in one pass; a refusal changes nothing. The new epic is appended after the
epics that exist.
"""

from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwwork.domain.epic import Epic
from nwwork.domain.epic_id import epic_id
from nwwork.domain.refusal_of import refusal_of


def _blank(text: str) -> bool:
    return not text.strip()


def plan_add_epic(
    epics: tuple[Epic, ...], epic_text: str, description: str, goal: str
) -> Built[Epic] | Refused:
    identifier = epic_id(epic_text)
    defects: list[Defect] = []
    if isinstance(identifier, Refused):
        defects.extend(identifier.defects)
    elif any(epic.id == identifier.value for epic in epics):
        defects.append(
            Defect(
                f"EpicExists: {epic_text}",
                "One id names one epic, and this id is already recorded.",
                "Choose another epic id, or read the existing epic in nwwork list.",
            )
        )
    if _blank(description):
        defects.append(
            Defect(
                "EmptyDescription: the epic description is empty",
                "An epic is described before its features are planned, so its description is required.",
                "Give --description a non-empty text.",
            )
        )
    if _blank(goal):
        defects.append(
            Defect(
                "EmptyGoal: the epic goal is empty",
                "The goal says what the epic is for, so the goal is required and non-empty.",
                "Give --goal a non-empty text.",
            )
        )
    if defects:
        return refusal_of(defects)
    if isinstance(identifier, Refused):
        raise ValueError("an epic id that was refused has a defect")
    rank = 1 + max((epic.rank for epic in epics), default=0)
    return Built(
        Epic(id=identifier.value, description=description, goal=goal, rank=rank)
    )
