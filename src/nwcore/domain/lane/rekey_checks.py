"""The refusals of rekeying one ADR of a lane: the key, the register of the lane's ADR files, the lane's own additions and the
ADRs the selected one supersedes."""

from nwcore.domain.arguments.checks import exact, exact_text, refused_by_value
from nwcore.domain.lane.flag import flag
from nwcore.domain.lane.problem import problem
from nwcore.domain.lane.produced import produced
from nwcore.domain.lane.rekey_facts import RekeyFacts
from nwcore.result.outcome import Refused


@refused_by_value
def rekey_checks(flags: dict, observed: dict, facts: RekeyFacts, tool: str):
    values = exact(flags, dict, "rekey_checks", "flags")
    seen = exact(observed, dict, "rekey_checks", "observed")
    gate = exact(facts, RekeyFacts, "rekey_checks", "facts")
    label = exact_text(tool, "rekey_checks", "tool")
    key = flag(values, "key", gate.key_valid)
    if isinstance(key, Refused):
        return key.defects
    key_text = values["key"]
    entries = (
        tuple(seen.get("register", ()))
        if gate.lane_ok and gate.adr_ok and produced(seen, "register")
        else None
    )
    keys = (
        tuple(dict.fromkeys(entry[0] for entry in entries))
        if entries is not None
        else ()
    )
    target = (
        tuple(row for row in entries if row[0] == key_text)
        if entries is not None
        else None
    )
    register_problems = (
        (
            problem(
                "AdrKeyClash",
                key_text,
                ", ".join(row[1] for row in target),
                "Keep one ADR file for the selected key.",
            ),
        )
        if target is not None and len(target) > 1
        else (
            problem(
                "AdrForeignLayout",
                key_text,
                "The selected ADR file does not have the supported layout.",
                "Migrate this ADR to the " + label + " layout before rekeying.",
            ),
        )
        if target and target[0][2] is False
        else ()
    )
    missing = (
        (
            problem(
                "DanglingReference",
                "--key",
                "The lane register has no ADR for this key.",
                "Supply the key of an ADR present in the lane.",
            ),
        )
        if target == ()
        else ()
    )
    own = (
        (
            problem(
                "InconsistentFacts",
                "--key",
                "The lane did not add this key since the merge base.",
                "Rekey only an ADR added by this lane.",
            ),
        )
        if gate.lane_ok
        and gate.trunk_tip_ok
        and gate.adr_ok
        and produced(seen, "base")
        and produced(seen, "adds")
        and produced(seen["adds"], "lane")
        and key_text not in seen.get("adds", {}).get("lane", {})
        else ()
    )
    superseded = (
        tuple(
            problem(
                "DanglingReference",
                predecessor,
                "The superseded ADR is absent from the lane register.",
                "Restore the superseded ADR before rekeying.",
            )
            for predecessor in seen.get("supersedes", {}).get(key_text, ())
            if predecessor not in keys
        )
        if target and len(target) == 1 and target[0][2] is True
        else ()
    )
    return (*register_problems, *missing, *own, *superseded)
