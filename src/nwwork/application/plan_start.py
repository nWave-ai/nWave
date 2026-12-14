"""The decision to open a lane: every precondition, decided on values, before any folder or git effect.

Preconditions (ADR-WORK-001 4.6): the feature exists, is ready, has an epic, has no open lane, its lane
lies in a folder git ignores, its folder and branch are free, and its trunk has a tip. Every defect
that can be decided is reported in one pass. The folder and branch checks run only when the lane is
observed closed: an open lane already owns that folder and branch, and its own defect says so.
"""

from nwcore.domain.lane.human_words import HumanWords
from nwcore.domain.lane.open_limit import OpenLimit, count_open_lanes, decide_open
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwwork.domain.configuration import Configuration
from nwwork.domain.feature_id import FeatureId, feature_id
from nwwork.domain.lane_location import LaneLocation, lane_location
from nwwork.domain.lane_observation import LaneObservation, Observed, Unobserved
from nwwork.domain.refusal_of import refusal_of
from nwwork.domain.start_facts import StartFacts
from nwwork.domain.start_plan import StartPlan
from nwwork.domain.work_item import WorkItem


def _find(items: tuple[WorkItem, ...], feature_text: str) -> WorkItem | Refused:
    identifier = feature_id(feature_text)
    if isinstance(identifier, Refused):
        return identifier
    for item in items:
        if item.id == identifier.value:
            return item
    return refusal_of(
        (
            Defect(
                f"UnknownFeature: {feature_text}",
                "Only a recorded feature can be started.",
                f"Add the feature first with nwwork add {feature_text} --title TEXT.",
            ),
        )
    )


def _readiness_defects(item: WorkItem) -> list[Defect]:
    if item.ready_at is None:
        return [
            Defect(
                f"FeatureNotReady: {item.id.text}",
                "A lane opens only for a feature committed to the current release.",
                f"Run nwwork ready {item.id.text} first, then start it again.",
            )
        ]
    return []


def _epic_defects(item: WorkItem) -> list[Defect]:
    if item.epic is None:
        return [
            Defect(
                f"FeatureHasNoEpic: {item.id.text}",
                "The lane folder is built from the epic, and this slice has no verb to assign an epic to a recorded feature.",
                "Record the feature again under a new id with --epic EPIC, after nwwork epic add EPIC if the epic does not exist.",
            )
        ]
    return []


def _lane_defects(feature: FeatureId, observation: LaneObservation) -> list[Defect]:
    if isinstance(observation, Unobserved):
        return [
            Defect(
                f"LaneStateUnknown: {feature.text}",
                f"A git query that reads the lanes failed ({observation.reason}), so it is not known whether a lane is open.",
                "Make the repository readable with git worktree list, then run nwwork start again.",
            )
        ]
    if isinstance(observation, Observed) and observation.worktree is not None:
        return [
            Defect(
                f"LaneAlreadyOpen: {feature.text} is open at {observation.worktree.path}",
                "A feature has one lane, and the lane is already open.",
                f"Work in the open lane at {observation.worktree.path}.",
            )
        ]
    return []


def _location_defects(facts: StartFacts, location: LaneLocation) -> list[Defect]:
    defects: list[Defect] = []
    if facts.root_ignored is False:
        root = location.root or "the repository root"
        defects.append(
            Defect(
                f"LayoutRootNotIgnored: {root}",
                "A lane folder must lie inside a folder git ignores, so that a lane is never committed by accident.",
                f"Add the line {location.root}/ to .gitignore, then run nwwork start again.",
            )
        )
    if facts.lane_path_free is False:
        defects.append(
            Defect(
                f"LanePathTaken: {location.path}",
                "The folder of the lane already exists, and a lane is never placed over another folder.",
                f"Move or remove {location.path} yourself, then run nwwork start again.",
            )
        )
    if facts.branch_free is False:
        defects.append(
            Defect(
                f"LaneBranchExists: {location.branch}",
                "The branch of the lane already exists, so a new lane cannot be created on it.",
                f"Check the branch with git log {location.branch}; if nothing on it is needed, remove it with git branch -d {location.branch}.",
            )
        )
    return defects


def _trunk_defects(facts: StartFacts, trunk: str) -> list[Defect]:
    if facts.trunk_tip is None:
        return [
            Defect(
                f"TrunkMissing: {trunk}",
                "A lane begins from the tip of the trunk, and the configured trunk has no tip here.",
                f"Create the branch {trunk} or set lanes.trunk to an existing branch in .nwave/config.json.",
            )
        ]
    return []


def _closed(observation: LaneObservation) -> bool:
    return isinstance(observation, Observed) and observation.worktree is None


def plan_start(  # noqa: PLR0913, PLR0917 - each value is a caller decision: the items, the configuration, the feature, the observations, the facts and the human's words
    items: tuple[WorkItem, ...],
    config: Configuration,
    feature_text: str,
    observations: dict[FeatureId, LaneObservation],
    facts: StartFacts,
    authorized_by: str | None = None,
) -> Built[StartPlan] | Refused:
    found = _find(items, feature_text)
    if isinstance(found, Refused):
        return found
    item = found
    observation = observations[item.id]
    defects: list[Defect] = [
        *_readiness_defects(item),
        *_epic_defects(item),
        *_lane_defects(item.id, observation),
    ]
    located: LaneLocation | None = None
    if item.epic is not None:
        location = lane_location(config, item)
        if isinstance(location, Refused):
            defects.extend(location.defects)
        else:
            located = location.value
            if _closed(observation):
                defects.extend(_location_defects(facts, located))
    defects.extend(_trunk_defects(facts, config.trunk))
    if defects:
        return refusal_of(defects)
    if located is None or facts.trunk_tip is None:
        raise ValueError("a start without defects has a lane location and a trunk tip")
    permit = _open_permit(facts, config, authorized_by)
    if isinstance(permit, Refused):
        return permit
    return Built(
        StartPlan(
            location=located,
            trunk_tip=facts.trunk_tip,
            authorized_by=permit.value,
        )
    )


def _open_permit(
    facts: StartFacts, config: Configuration, authorized_by: str | None
) -> Built[str | None] | Refused:
    """The open limit decision of a start, taken after every other precondition so each keeps its own text. Returns the human's
    words when they authorized the start, or None when none were needed."""
    if facts.counted is None:
        return refusal_of(
            (
                Defect(
                    "LaneListingUnreadable",
                    "the worktrees and branches of the repository could not be read, so the lanes already open cannot be counted.",
                    "Read the worktrees and branches of the repository again; nothing was started.",
                ),
            )
        )
    counted = count_open_lanes(*facts.counted, config.trunk)
    if isinstance(counted, Refused):
        return refusal_of(counted.defects)
    decision = decide_open(
        OpenLimit(config.open_limit), counted.value, HumanWords(authorized_by)
    )
    if isinstance(decision, Refused):
        return refusal_of(decision.defects)
    return Built(decision.value.words if decision.value.authorized else None)
