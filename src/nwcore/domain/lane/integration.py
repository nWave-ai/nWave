"""The refusals of integrating a lane into trunk: the two commit values, the root checkout and its cleanliness, the trunk
tip, and whether the candidate descends from the expected commit. The result is the expected and candidate commit values."""

from nwcore.domain.arguments.checks import exact, exact_text, refused_by_value
from nwcore.domain.lane.commit_flag import commit_flag
from nwcore.domain.lane.integration_facts import IntegrationFacts
from nwcore.domain.lane.problem import problem
from nwcore.domain.lane.produced import produced
from nwcore.domain.lane.refused_defects import refused_defects
from nwcore.result.checks import checked
from nwcore.result.outcome import Built


@refused_by_value
def integration(flags: dict, observed: dict, facts: IntegrationFacts, tool: str):
    values = exact(flags, dict, "integration", "flags")
    seen = exact(observed, dict, "integration", "observed")
    gate = exact(facts, IntegrationFacts, "integration", "facts")
    label = exact_text(tool, "integration", "tool")
    expected = commit_flag(values, "expected")
    candidate = commit_flag(values, "candidate")
    candidate_known = isinstance(candidate, Built)
    resolved = (
        checked(
            seen.get("candidate"),
            ()
            if seen.get("candidate")
            else (
                problem(
                    "DanglingReference",
                    "--candidate",
                    "The candidate is not a commit in this repository.",
                    "Supply a full existing commit id from lane compose.",
                ),
            ),
        )
        if gate.repository_ok and candidate_known and produced(seen, "candidate")
        else None
    )
    checkout = (
        (
            problem(
                "NotOnTrunk",
                "",
                f"Root HEAD is {seen.get('head')}, not refs/heads/{gate.trunk}.",
                "Check out the declared trunk in the repository root.",
            ),
        )
        if gate.repository_ok
        and gate.trunk_known
        and produced(seen, "head")
        and seen.get("head") != "refs/heads/" + gate.trunk
        else ()
    )
    dirty = (
        tuple(
            problem(
                "TrunkDirty",
                path,
                "The root worktree has uncommitted changes.",
                "Commit or restore the root worktree before integrating.",
            )
            for _, path in seen.get("rootstatus", ())
        )
        if gate.repository_ok and produced(seen, "rootstatus")
        else ()
    )
    candidate_value = candidate.value if candidate_known else None
    moved = (
        (
            problem(
                "TrunkMoved",
                "",
                f"Expected {expected.value}; observed {gate.trunk_tip}.",
                "Run "
                + label
                + " lane compose again and use its EXPECTED and CANDIDATE values.",
            ),
        )
        if isinstance(expected, Built)
        and gate.trunk_tip_known
        and gate.trunk_tip not in (expected.value, candidate_value)
        else ()
    )
    forward = (
        (
            problem(
                "NotFastForward",
                "",
                "The candidate does not descend from the expected commit.",
                "Run " + label + " lane compose again before integrating.",
            ),
        )
        if gate.repository_ok
        and isinstance(expected, Built)
        and isinstance(resolved, Built)
        and produced(seen, "descends")
        and not seen.get("descends")
        else ()
    )
    return checked(
        (values.get("expected"), seen.get("candidate")),
        (
            *refused_defects((expected, candidate, resolved)),
            *checkout,
            *dirty,
            *moved,
            *forward,
        ),
    )
