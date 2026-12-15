"""Opens a lane from data: checks the request, reads the checkout, lets the planner ask for each fact in decision order, then
runs the write phase inside one envelope.

The envelope is one try around every step after the first write is attempted. An exception of any type from any step is
rolled back with everything the open attempted, and the open returns one typed refusal, WRITE_FAILED, that names the step and
the type of the exception. An expected failure a step returns is rolled back the same way and reports its own refusal. If the
rollback itself stops, the rollback refusal says what remains. Nothing is read or written before the planner has decided.

The whole records of the call are checked by their exact type first; a record of another shape is a programming error, raised
with what, why and how, and nothing is read or written.
"""

from __future__ import annotations

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING

from nwcore.domain.lane.guard_outcome import GuardOutcome
from nwcore.domain.storage.lane_temporary_folder import LaneTemporaryFolder
from nwcore.lane.open import system_ports as ports
from nwcore.lane.open.hook_report import HookReport
from nwcore.lane.open.lane_flavour import LaneFlavour
from nwcore.lane.open.lane_opened import LaneOpened
from nwcore.lane.open.lane_refused import LaneRefused
from nwcore.lane.open.lane_writes import LaneWrites
from nwcore.lane.open.open_request import OpenRequest
from nwcore.lane.open.plan_lane_open import base_revision, plan_lane_open
from nwcore.lane.open.records import (
    exact_path_or,
    exact_value,
    require_record,
    type_name_of,
)
from nwcore.lane.open.refusal_kind import RefusalKind
from nwcore.lane.open.write_ledger import WriteLedger


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.lane.open.lane_plan import LanePlan
    from nwcore.lane.open.write_refusals import Failure


def open_lane(request: OpenRequest, flavour: LaneFlavour) -> LaneOpened | LaneRefused:
    """Opens the lane the request names, as the flavour declares it, or returns the refusal and leaves nothing behind."""
    require_record(request, OpenRequest, "request")
    require_record(flavour, LaneFlavour, "flavour")
    checked = request.checked()
    if isinstance(checked, LaneRefused):
        return checked
    checkout = exact_path_or(ports.read_checkout(checked.source), LaneRefused)
    if isinstance(checkout, LaneRefused):
        return checkout
    resolved = replace(checked, source=checkout)
    reads = exact_value(ports.SystemLaneReads(checkout, flavour), ports.SystemLaneReads)
    planned = plan_lane_open(resolved, flavour, reads)
    if isinstance(planned, LaneRefused):
        return planned
    if flavour.guards:
        capability = exact_value(
            ports.undo_capability(checkout), LaneRefused, type(None)
        )
        if isinstance(capability, LaneRefused):
            return capability
    return _write(resolved, flavour, planned)


def _write(
    request: OpenRequest, flavour: LaneFlavour, plan: LanePlan
) -> LaneOpened | LaneRefused:
    final = exact_path_or(ports.resolve_folder(plan.folder), LaneRefused)
    if isinstance(final, LaneRefused):
        return final
    ledger = WriteLedger(request.source, plan)
    writes = exact_value(LaneWrites(ledger), LaneWrites)
    try:
        outcome = _steps(writes, ledger, request, flavour, plan, final)
    except Exception as error:
        return _undo(ledger, partial(_write_failed, ledger.step, type_name_of(error)))
    if isinstance(outcome, LaneOpened):
        return outcome
    return _undo(ledger, outcome)


def _steps(  # noqa: PLR0913, PLR0917
    writes: LaneWrites,
    ledger: WriteLedger,
    request: OpenRequest,
    flavour: LaneFlavour,
    plan: LanePlan,
    final: Path,
) -> LaneOpened | Failure:
    """The write phase, in order. Each step sets the name the envelope reports if it raises. The port records what each
    creating step makes in the ledger at its success, so a rollback undoes it even when a later step raises. Returns the
    opened lane, or the Failure of the first step that failed."""
    checkout = request.source
    dest = plan.folder
    if plan.lane_folder is not None:
        folder = LaneTemporaryFolder(plan.lane_folder)
        ledger.step = "make_folder"
        failure = exact_value(writes.make_folder(folder), partial, type(None))
        if failure is not None:
            return failure
        ledger.step = "check_folder"
        failure = exact_value(writes.check_folder(folder), partial, type(None))
        if failure is not None:
            return failure
    ledger.step = "add_worktree"
    failure = exact_value(
        writes.add_worktree(
            checkout,
            dest,
            plan.branch,
            plan.base_commit,
            base_revision(request, flavour),
        ),
        partial,
        type(None),
    )
    if failure is not None:
        return failure
    hooks = None
    if flavour.guards:
        ledger.step = "snapshot_hooks"
        exact_value(writes.snapshot_hooks(checkout), type(None))
        ledger.step = "install_hooks"
        installed = exact_value(
            writes.install_hooks(checkout, dest, flavour.hooks_installer),
            HookReport,
            partial,
        )
        if not isinstance(installed, HookReport):
            return installed
        hooks = installed
        ledger.step = "snapshot_guard"
        exact_value(writes.snapshot_guard(checkout), type(None))
        ledger.step = "install_guard"
        outcome = exact_value(writes.install_guard(checkout), GuardOutcome, partial)
        if not isinstance(outcome, GuardOutcome):
            return outcome
    if flavour.excludes_lanes:
        ledger.step = "exclude_lanes"
        failure = exact_value(writes.exclude_lanes(checkout, dest), partial, type(None))
        if failure is not None:
            return failure
    return LaneOpened(
        folder=final,
        branch=plan.branch,
        commit=plan.base_commit,
        lane_folder=plan.lane_folder,
        hooks=hooks,
        notes=plan.notes,
        authorized_by=plan.authorized_by,
    )


def _undo(ledger: WriteLedger, failure: Failure) -> LaneRefused:
    """Rolls back everything the ledger owns, then reports the failure. A rollback that keeps something is reported instead, as
    ROLLBACK_STOPPED, which names what remains and carries this failure as its cause."""
    rollback = exact_value(ports.roll_back(ledger, failure), LaneRefused, type(None))
    return failure() if rollback is None else rollback


def _write_failed(step: str, type_name: str) -> LaneRefused:
    """The refusal of a step that raised: it names the step and the type of the exception, never the exception's text."""
    return LaneRefused(RefusalKind.WRITE_FAILED, (("step", step), ("type", type_name)))
