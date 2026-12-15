"""The rounds record read for an owner's acceptance of an examination by waiver; nwcore holds the rules.

An examination is accepted by waiver only at the last allowed one, and the count of examinations lives in the
scope's private rounds record. This module reads that record and asks nwcore's two rules about it; it never
writes the record, so an acceptance counts no examination.
"""

from __future__ import annotations

from nwcore.examine import examine_rounds
from nwcore.result.outcome import Built, Refused
from nwdes.configuration import examine_workspace
from nwdes.shell import probe


def admission(workspaces, handoff, examine, level, counting=None):
    """Built(None) when an owner's waiver accepts the examination now, Built(defect) when it does not.

    ``counting`` is the outcome of the examination being closed right now: the record is read as if that one
    were already counted, because the close prints its guidance before the round is written.
    """
    state = probe.rounds_state(workspaces, handoff)
    if isinstance(state, Refused):
        return state
    record = state.value
    if counting is not None:
        record = examine_rounds.counted(record, counting)
    return Built(examine_rounds.accept_refusal(record, examine, level))


def exhausted(workspaces, handoff, examine, level):
    """Built(True) when the level's examinations are used up and the last one did not pass."""
    state = probe.rounds_state(workspaces, handoff)
    if isinstance(state, Refused):
        return state
    return Built(
        examine_rounds.refusal_of(
            state.value,
            examine,
            level,
            longer_level_command=examine_workspace.WORDING.longer_level_command,
        )
        is not None
    )


def examinations_counted(workspaces, handoff):
    """Built(n): the examinations the scope's rounds record counts, 0 when none is kept; Refused when it cannot be read."""
    state = probe.rounds_state(workspaces, handoff)
    if isinstance(state, Refused):
        return state
    return Built(0 if state.value is None else state.value.examinations)
