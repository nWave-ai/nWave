"""The comparison of a flow's judge ids with the judge functions of the judges module the tool names.

Pure: the caller passes the two sets, and nothing is imported here. A judge id with no function of its name, and a function
with no judge id, are each one refusal that names the name, so a flow and its module agree before any verb runs.
"""

from __future__ import annotations

from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwcore.result.refusal import Refusal


def judge_name_refusal(
    declared: frozenset[str], functions: frozenset[str]
) -> Built[None] | Refused:
    defects = [
        *(_without_function(name) for name in sorted(declared - functions)),
        *(_without_declaration(name) for name in sorted(functions - declared)),
    ]
    if not defects:
        return Built(None)
    return Refused(Refusal(defects[0], tuple(defects[1:])))


def _without_function(name: str) -> Defect:
    return Defect(
        what=f"schema is invalid: [[judge]] '{name}' has no function named '{name}' in the judges module",
        why="a judge runs only as the function of its own name, so a judge with no function would never run",
        how=f"add a function named '{name}' to the judges module, or remove the [[judge]] row '{name}'",
        origin=f"judge id {name}",
    )


def _without_declaration(name: str) -> Defect:
    return Defect(
        what=f"schema is invalid: the judges module holds the function '{name}' that no [[judge]] row declares",
        why="a judge function that no [[judge]] row declares would run without a reason and a removal condition on record",
        how=f"add a [[judge]] row with id '{name}', its reason and its remove_when, or remove the function '{name}'",
        origin=f"judge function {name}",
    )
