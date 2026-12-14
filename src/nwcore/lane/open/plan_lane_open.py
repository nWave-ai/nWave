"""The plan of a lane open. It asks the reads for each fact in the order the open has always checked them, and returns the
plan or the first refusal. A read is made only when every refusal decided before it has been ruled out, so a refused open
does not touch what a later check would read. A flavour whose trunk is not a usable branch name is refused before any read;
a base that names no commit is refused before a destination that exists; the destination is refused before the name is
checked; a storage refusal comes before a lane folder that exists; the hook and guard refusals come last. Every refusal
here is decided before the first write, so a refused open has written nothing.

A trunk-tip flavour starts at its trunk: a bare branch name is read as refs/heads/<name>, so a tag with the same name never decides the base; a full ref is used as written.

The module imports no effect module: the reads arrive through the LaneReads port, and a test answers them with values.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

from nwcore.domain.lane.human_words import HumanWords
from nwcore.domain.lane.open_limit import OpenLimit, count_open_lanes, decide_open
from nwcore.domain.storage.policy import StoragePolicy
from nwcore.lane.open.admission import storage_notes, storage_refusal
from nwcore.lane.open.base_rule import BaseRule
from nwcore.lane.open.lane_flavour import LaneFlavour
from nwcore.lane.open.lane_layout import LaneLayout
from nwcore.lane.open.lane_note import LaneNote
from nwcore.lane.open.lane_plan import LanePlan
from nwcore.lane.open.lane_refused import LaneRefused
from nwcore.lane.open.note_kind import NoteKind
from nwcore.lane.open.open_request import OpenRequest
from nwcore.lane.open.records import (
    exact_bool,
    exact_path_or,
    exact_value,
    require_record,
    safe_text,
)
from nwcore.lane.open.refusal_kind import RefusalKind
from nwcore.lane.open.storage_facts import StorageFacts
from nwcore.result.outcome import Refused


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.lane.open.lane_reads import LaneReads


def destination_of(request: OpenRequest, flavour: LaneFlavour) -> Path | None:
    """The worktree folder of the lane: lanes/<name> inside the checkout, or the destination the request names."""
    if flavour.layout is LaneLayout.IN_TREE:
        return request.source / "lanes" / request.name
    return request.destination


def usable_trunk(trunk: object) -> bool:
    """A trunk is usable when it is an exact, non-empty text: a branch name, or a full ref such as refs/heads/main."""
    return type(trunk) is str and trunk != ""


def base_revision(request: OpenRequest, flavour: LaneFlavour) -> str | None:
    """The revision the lane starts at. A trunk-tip flavour starts at its trunk: a full ref (refs/...) is used as written,
    and a bare branch name is read as refs/heads/<name>, so a tag with the same name never decides the base. A trunk that
    is not usable names no revision; plan_lane_open refuses such a flavour before it asks for a base."""
    if flavour.base_rule is BaseRule.TRUNK_TIP:
        trunk = flavour.trunk
        if not usable_trunk(trunk):
            return None
        return trunk if trunk.startswith("refs/") else "refs/heads/" + trunk
    return request.base


def plan_lane_open(
    request: OpenRequest, flavour: LaneFlavour, reads: LaneReads
) -> LanePlan | LaneRefused:
    require_record(request, OpenRequest, "request")
    require_record(flavour, LaneFlavour, "flavour")
    trunk = flavour.trunk
    if flavour.base_rule is BaseRule.TRUNK_TIP and not usable_trunk(trunk):
        return LaneRefused(RefusalKind.TRUNK_UNUSABLE, (("trunk", safe_text(trunk)),))
    checked = request.checked()
    if isinstance(checked, LaneRefused):
        return checked
    destination = destination_of(checked, flavour)
    if destination is None:
        return LaneRefused(RefusalKind.DESTINATION_MISSING, (("name", checked.name),))
    revision = base_revision(checked, flavour)
    commit = exact_value(reads.commit(revision), str, type(None))
    if commit is None:
        return LaneRefused(
            RefusalKind.BASE_UNRESOLVED,
            (("base", revision), ("checkout", checked.source)),
        )
    if exact_bool(reads.destination_exists(destination), "destination answer"):
        return LaneRefused(
            RefusalKind.DESTINATION_EXISTS, (("destination", destination),)
        )
    if not _is_one_segment(checked.name):
        return LaneRefused(RefusalKind.NAME_NOT_ONE_SEGMENT, (("name", checked.name),))
    notes: tuple[LaneNote, ...] = ()
    if flavour.storage is not None:
        policy = exact_value(reads.storage_policy(), StoragePolicy, LaneRefused)
        if isinstance(policy, LaneRefused):
            return policy
        volume = exact_value(reads.volume(destination, policy), StorageFacts)
        refusal = storage_refusal(
            volume, policy, partial(reads.free_bytes, destination)
        )
        if refusal is not None:
            return refusal
        notes = storage_notes(volume)
    lane_folder = None
    if flavour.layout is LaneLayout.DESTINATION:
        lane_folder = exact_path_or(reads.lane_folder(checked.name), type(None))
        if lane_folder is None:
            return LaneRefused(
                RefusalKind.NAME_NOT_TEXT, (("value", safe_text(checked.name)),)
            )
        if exact_bool(reads.folder_exists(lane_folder), "folder answer"):
            return LaneRefused(
                RefusalKind.LANE_FOLDER_EXISTS, (("folder", lane_folder),)
            )
    hooks_before = None
    if flavour.guards:
        refusal = exact_value(reads.hooks_path_refusal(), LaneRefused, type(None))
        if refusal is not None:
            return refusal
        refusal = exact_value(reads.guard_refusal(), LaneRefused, type(None))
        if refusal is not None:
            return refusal
        before = exact_value(reads.hooks_before(), tuple, LaneRefused)
        if isinstance(before, LaneRefused):
            return before
        refusal = exact_value(reads.legacy_overwrite_refusal(), LaneRefused, type(None))
        if refusal is not None:
            return refusal
        hooks_before = before
    if lane_folder is not None:
        lines = exact_value(reads.legacy_lines(checked.name), tuple)
        notes = (
            *notes,
            *(LaneNote(NoteKind.LEGACY_FOLDER, (("line", line),)) for line in lines),
        )
    authorized_by = (
        None
        if flavour.open_limit is None
        else _open_limit_permit(checked, flavour, reads)
    )
    if isinstance(authorized_by, LaneRefused):
        return authorized_by
    return LanePlan(
        branch=flavour.branch_prefix + checked.name,
        folder=destination,
        base_commit=commit,
        lane_folder=lane_folder,
        notes=notes,
        hooks_before=hooks_before,
        authorized_by=authorized_by,
    )


def _open_limit_permit(
    request: OpenRequest, flavour: LaneFlavour, reads: LaneReads
) -> LaneRefused | str | None:
    """The open limit decision of this open, taken after every other refusal so each of those keeps its own text. Returns
    the human's words when they authorized the open, None when no words were needed, or the refusal with what, why and how."""
    trunk = flavour.trunk if usable_trunk(flavour.trunk) else ""
    listings = exact_value(reads.counted_lanes(trunk), tuple, LaneRefused)
    if isinstance(listings, LaneRefused):
        return listings
    counted = count_open_lanes(*listings, trunk)
    if isinstance(counted, Refused):
        defect = counted.defects[0]
        return LaneRefused(
            RefusalKind.COUNTED_LANES_UNREADABLE,
            (("what", defect.what), ("why", defect.why), ("how", defect.how)),
        )
    decision = decide_open(
        OpenLimit(flavour.open_limit), counted.value, HumanWords(request.words)
    )
    if isinstance(decision, Refused):
        defect = decision.defects[0]
        return LaneRefused(
            RefusalKind.OPEN_LIMIT_HELD,
            (("what", defect.what), ("why", defect.why), ("how", defect.how)),
        )
    return decision.value.words if decision.value.authorized else None


def _is_one_segment(name: str) -> bool:
    return name not in ("", ".", "..") and "/" not in name
