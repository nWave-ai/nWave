"""The decision to record a backlog feature: a valid unused id, a non-empty title, a known epic or none.

Every defect is reported in one pass and a refusal changes nothing. A new feature is appended after
the features of its epic group (its epic, or none), so ranks count within the group.
"""

from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwwork.domain.epic import Epic
from nwwork.domain.epic_id import EpicId, epic_id
from nwwork.domain.feature_draft import FeatureDraft
from nwwork.domain.feature_id import FeatureId, feature_id
from nwwork.domain.item_record import SIZES
from nwwork.domain.refusal_of import refusal_of
from nwwork.domain.work_item import WorkItem


def _identity_defects(
    items: tuple[WorkItem, ...], feature_text: str
) -> tuple[FeatureId | None, list[Defect]]:
    identifier = feature_id(feature_text)
    if isinstance(identifier, Refused):
        return None, list(identifier.defects)
    if any(item.id == identifier.value for item in items):
        return None, [
            Defect(
                f"FeatureExists: {feature_text}",
                "One id names one feature, and this id is already recorded.",
                "Choose another feature id, or read the existing feature in nwwork list.",
            )
        ]
    return identifier.value, []


def _epic_defects(
    epics: tuple[Epic, ...], epic_text: str | None
) -> tuple[EpicId | None, list[Defect]]:
    if epic_text is None:
        return None, []
    identifier = epic_id(epic_text)
    if isinstance(identifier, Refused):
        return None, list(identifier.defects)
    if not any(epic.id == identifier.value for epic in epics):
        return None, [
            Defect(
                f"UnknownEpic: {epic_text}",
                "A feature belongs to an epic that is already recorded.",
                f"Record the epic first with nwwork epic add {epic_text} --description TEXT --goal TEXT.",
            )
        ]
    return identifier.value, []


def _alias_defects(aliases: tuple[str, ...]) -> list[Defect]:
    return [
        Defect(
            f"InvalidAlias: {alias!r}",
            "An alias is an old id: a non-empty text with no space.",
            "Give --alias a non-empty text with no space, or leave it out.",
        )
        for alias in aliases
        if not alias or any(character.isspace() for character in alias)
    ]


def plan_add_feature(
    items: tuple[WorkItem, ...], epics: tuple[Epic, ...], draft: FeatureDraft
) -> Built[WorkItem] | Refused:
    identifier, identity_defects = _identity_defects(items, draft.feature)
    epic, epic_defects = _epic_defects(epics, draft.epic)
    defects = [*identity_defects, *epic_defects]
    if not draft.title.strip():
        defects.append(
            Defect(
                "EmptyTitle: the title is empty",
                "The title says what the feature is, so it is required and non-empty.",
                "Give --title a non-empty text.",
            )
        )
    if draft.size is not None and draft.size not in SIZES:
        defects.append(
            Defect(
                f"InvalidSize: {draft.size!r}",
                "The size is S, M or L when it is given.",
                "Give --size S, --size M or --size L, or leave it out.",
            )
        )
    defects.extend(_alias_defects(draft.aliases))
    if defects:
        return refusal_of(defects)
    if identifier is None:
        raise ValueError("a feature id that was refused has a defect")
    group_ranks = [item.rank for item in items if item.epic == epic]
    return Built(
        WorkItem(
            id=identifier,
            title=draft.title,
            text=draft.text,
            epic=epic,
            size=draft.size,
            rank=1 + max(group_ranks, default=0),
            aliases=draft.aliases,
            ready_at=None,
        )
    )
