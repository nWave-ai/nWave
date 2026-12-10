"""The refusals of composing a lane: uncommitted lane changes, the conflicts of the read-only merge, the ADR keys that trunk and
the lane added with different bodies, and the ADR files that clash on one key."""

from nwcore.domain.arguments.checks import exact, exact_text, refused_by_value
from nwcore.domain.documents.adr.adr_body_equal import adr_body_equal
from nwcore.domain.documents.adr.specs import AdrSpecs
from nwcore.domain.lane.compose_facts import ComposeFacts
from nwcore.domain.lane.problem import problem
from nwcore.domain.lane.produced import produced
from nwcore.domain.lane.tracked_changes import tracked_changes
from nwcore.domain.schema.available import available


@refused_by_value
def compose_checks(
    observed: dict, facts: ComposeFacts, specs: AdrSpecs, tool: str
) -> tuple:
    seen = exact(observed, dict, "compose_checks", "observed")
    gate = exact(facts, ComposeFacts, "compose_checks", "facts")
    exact(specs, AdrSpecs, "compose_checks", "specs")
    label = exact_text(tool, "compose_checks", "tool")
    can_merge = gate.lane_ok and gate.trunk_tip_ok
    merge = seen["merge"] if produced(seen, "merge") else {}
    adds = seen["adds"] if produced(seen, "adds") else {}
    clean = (
        tracked_changes(tuple(seen["status"]), "LaneUncommitted")
        if gate.lane_ok and produced(seen, "status")
        else ()
    )
    conflicts = (
        tuple(
            problem(
                "MergeConflict",
                path,
                "The read-only merge found conflicting changes.",
                "Resolve the changes on the lane and commit them before composing.",
            )
            for path in merge["conflicts"]
        )
        if can_merge and produced(merge, "conflicts")
        else ()
    )
    taken = (
        tuple(
            problem(
                "AdrKeyTaken",
                key,
                "Trunk and lane added different bodies at the same ADR key.",
                f"Run {label} lane rekey --key {key} for this feature.",
            )
            for key, body in adds["trunk"].items()
            if key in adds["lane"]
            and available(body)
            and available(adds["lane"][key])
            and not adr_body_equal(specs, key, body, adds["lane"][key])
        )
        if can_merge
        and gate.adr_ok
        and produced(seen, "base")
        and produced(adds, "trunk")
        and produced(adds, "lane")
        else ()
    )
    clashes = (
        tuple(
            problem(
                "AdrKeyClash",
                key,
                ", ".join(paths),
                "Keep one ADR file for each key before composing.",
            )
            for key, paths in merge["adr"].items()
            if len(paths) > 1
        )
        if can_merge and gate.adr_ok and produced(merge, "adr")
        else ()
    )
    return (*clean, *taken, *conflicts, *clashes)
