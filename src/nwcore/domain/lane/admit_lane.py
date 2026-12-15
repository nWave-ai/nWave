"""The admission of a lane verb (open, compose, rekey, integrate): the checks over the observations the shell read, decided
before any effect. Pure: the shell reads every value and passes it in, the tool name arrives as a value, and the verb's plan
is built only when every check passes."""

from nwcore.domain.arguments.argument_refused import ArgumentRefused
from nwcore.domain.arguments.checks import exact, exact_text, refused_by_value
from nwcore.domain.configuration.common_keys import LANES_OPEN_LIMIT, LANES_TRUNK
from nwcore.domain.documents.adr.specs import AdrSpecs
from nwcore.domain.lane.candidate import Candidate
from nwcore.domain.lane.checkout import Checkout
from nwcore.domain.lane.cleanup_facts import CleanupFacts
from nwcore.domain.lane.commit_flag import commit_flag
from nwcore.domain.lane.compose_checks import compose_checks
from nwcore.domain.lane.compose_facts import ComposeFacts
from nwcore.domain.lane.compose_plan import ComposePlan
from nwcore.domain.lane.configuration import configuration
from nwcore.domain.lane.disposable import Disposable
from nwcore.domain.lane.finalization import finalization
from nwcore.domain.lane.flag import flag
from nwcore.domain.lane.human_words import HumanWords
from nwcore.domain.lane.integration import integration
from nwcore.domain.lane.integration_facts import IntegrationFacts
from nwcore.domain.lane.integration_plan import IntegrationPlan
from nwcore.domain.lane.lanes_root import configured_lanes_root
from nwcore.domain.lane.location import LaneLocation, default_branch
from nwcore.domain.lane.observation_defects import observation_defects
from nwcore.domain.lane.open_limit import OpenLimit, count_open_lanes, decide_open
from nwcore.domain.lane.open_plan import OpenPlan
from nwcore.domain.lane.placement import LanePlacementRefused, lane_placement
from nwcore.domain.lane.prepare_facts import PrepareFacts
from nwcore.domain.lane.problem import problem
from nwcore.domain.lane.produced import produced
from nwcore.domain.lane.refused_defects import refused_defects
from nwcore.domain.lane.rekey_checks import rekey_checks
from nwcore.domain.lane.rekey_facts import RekeyFacts
from nwcore.domain.lane.rekey_plan import RekeyPlan
from nwcore.domain.lane.storage_defects import storage_defects
from nwcore.result.checks import checked
from nwcore.result.outcome import Built, Refused


def _location(root: str, feature: str, observed: dict):
    """The lane location of the feature, or None when the configured root cannot place it (already reported)."""
    try:
        path = lane_placement(
            configured_lanes_root(dict(observed.get("config", {}))), feature
        )
    except LanePlacementRefused:
        return None
    if isinstance(path, ArgumentRefused):
        return None
    branch = observed.get("lane_branch") or default_branch(feature)
    return LaneLocation(root, feature, path, branch)


def _feature(flags: dict, valid: bool):
    """The feature flag: absent is refused by flag; a value the shell found invalid is a defect of --feature."""
    supplied = flag(flags, "feature", True)
    if isinstance(supplied, Refused):
        return supplied
    return checked(
        supplied.value,
        ()
        if valid
        else (
            problem(
                "LaneOutsideProject",
                "--feature",
                "The value is not a valid feature id.",
                "Supply a lowercase feature id with digits and hyphens.",
            ),
        ),
    )


def _exists(lane, tool: str):
    if lane is None:
        return None
    return checked(
        lane,
        ()
        if lane.get("path") == "worktree" and lane.get("branch")
        else (
            problem(
                "DanglingReference",
                "--feature",
                "No worktree for this feature is open on its lane branch.",
                f"Run {tool} lane open for this feature.",
            ),
        ),
    )


def _previous(
    flags: dict, facts: PrepareFacts, exists, ready: bool, tool: str
) -> tuple:
    """The defects of the feature's previous handoff, judged only for a rekey of an open lane."""
    if not (isinstance(exists, Built) and ready):
        return ()
    if not facts.inspected:
        return (
            problem(
                "FeatureUnknown",
                flags["feature"],
                "The lane has no feature handoff.",
                f"Run {tool} feature new inside the lane.",
            ),
        )
    return facts.inspection_defects


def _open_permit(seen: dict, open_limit, trunk: str, present: bool, values: dict):
    """The open limit decision of an open that adds a lane. A lane that already exists is reported as PRESENT and is not
    an addition, so it needs no decision. The counted lanes are the neutral facts the observation carries. Returns
    the human's words when they authorized the open, or None; a refusal carries what, why and how."""
    if present:
        return Built(None)
    if not isinstance(open_limit, Built):
        return checked(
            None,
            (
                problem(
                    "ConfigurationMalformed",
                    LANES_OPEN_LIMIT,
                    "The open limit could not be read, so the open cannot be decided.",
                    f"Fix {LANES_OPEN_LIMIT} in .nwave/config.json, then retry.",
                ),
            ),
        )
    listings = seen.get("counted")
    if type(listings) is not tuple or len(listings) != 2:
        return checked(
            None,
            (
                problem(
                    "LaneListingUnreadable",
                    "--repo-root",
                    "the worktrees and branches of the repository could not be read, so the lanes already open cannot be counted.",
                    "Read the worktrees and branches of the repository again; nothing was opened.",
                ),
            ),
        )
    counted = count_open_lanes(*listings, trunk)
    if isinstance(counted, Refused):
        return counted
    decision = decide_open(
        OpenLimit(open_limit.value),
        counted.value,
        HumanWords(values.get("authorized_by")),
    )
    if isinstance(decision, Refused):
        return decision
    return Built(decision.value.words if decision.value.authorized else None)


@refused_by_value
def admit_lane(  # noqa: PLR0913, PLR0917 - each value is a caller decision: the verb, the flags, the observation, the gates the shell decided, the ADR specs and the tool name
    verb: str,
    flags: dict,
    observed: dict,
    facts: PrepareFacts,
    specs: AdrSpecs,
    tool: str,
):
    label = exact_text(verb, "admit_lane", "verb")
    values = exact(flags, dict, "admit_lane", "flags")
    seen = exact(observed, dict, "admit_lane", "observed")
    gate = exact(facts, PrepareFacts, "admit_lane", "facts")
    exact(specs, AdrSpecs, "admit_lane", "specs")
    tool_name = exact_text(tool, "admit_lane", "tool")
    root = flag(values, gate.root_flag, True)
    feature = _feature(values, gate.feature_valid)
    version = seen.get("git")
    git = checked(
        version,
        ()
        if version is not None and tuple(version) >= (2, 38)
        else (
            problem(
                "GitUnavailable",
                label,
                "Git 2.38 or newer could not be found.",
                "Install git >= 2.38 on PATH.",
            ),
        ),
    )
    repository = (
        checked(
            None,
            ()
            if seen.get("toplevel")
            else (
                problem(
                    "LaneOutsideProject",
                    "--repo-root",
                    "The root is not the main worktree's repository top level.",
                    "Supply the main worktree top level as --repo-root.",
                ),
            ),
        )
        if isinstance(root, Built)
        and isinstance(git, Built)
        and produced(seen, "toplevel")
        else None
    )
    settings = (
        configuration(dict(seen.get("config", {})), gate.config_label)
        if isinstance(root, Built)
        else (None, None, None, None)
    )
    trunk, disposable, adr, open_limit = settings
    trunk_tip = (
        checked(
            seen.get("trunk"),
            ()
            if seen.get("trunk")
            else (
                problem(
                    "DanglingReference",
                    LANES_TRUNK,
                    "The declared trunk branch does not exist.",
                    "Create the declared trunk branch with git.",
                ),
            ),
        )
        if isinstance(repository, Built)
        and isinstance(trunk, Built)
        and produced(seen, "trunk")
        else None
    )
    location = (
        _location(root.value, feature.value, seen)
        if isinstance(root, Built) and isinstance(feature, Built)
        else None
    )
    confined = (
        checked(
            None,
            (
                problem(
                    "LaneOutsideProject",
                    location.path,
                    "The resolved lane path leaves the repository.",
                    "Choose an in-project lane path without an external symlink.",
                ),
            )
            if seen.get("lane_outside")
            else (),
        )
        if isinstance(repository, Built)
        and isinstance(feature, Built)
        and produced(seen, "lane_outside")
        else None
    )
    lane = (
        seen["lane"] if isinstance(confined, Built) and produced(seen, "lane") else None
    )
    common = (
        *refused_defects(
            (
                root,
                feature,
                git,
                repository,
                confined,
                trunk,
                disposable,
                adr,
                trunk_tip,
            )
        ),
        *observation_defects(seen),
    )
    if label == "integrate":
        candidate = integration(
            values,
            seen,
            IntegrationFacts(
                repository_ok=isinstance(repository, Built),
                trunk=trunk.value if isinstance(trunk, Built) else "",
                trunk_known=isinstance(trunk, Built),
                trunk_tip=seen.get("trunk") if isinstance(trunk_tip, Built) else "",
                trunk_tip_known=isinstance(trunk_tip, Built),
            ),
            tool_name,
        )
        cleanup = finalization(
            CleanupFacts(
                lane={} if lane is None else lane,
                observed=seen,
                patterns=tuple(disposable.value)
                if isinstance(disposable, Built)
                else (),
                patterns_known=isinstance(disposable, Built),
                candidate_known=isinstance(commit_flag(values, "candidate"), Built),
            ),
            tool_name,
        )
        admitted = checked(None, (*common, *refused_defects((candidate, cleanup))))
        if isinstance(admitted, Refused):
            return admitted
        expected, resolved = candidate.value
        classified, worktree, branch = cleanup.value
        return Built(
            IntegrationPlan(
                Checkout(root.value, trunk.value),
                Candidate(expected, resolved),
                location,
                tuple(Disposable(path) for path in classified),
                worktree,
                lane["branch"] if branch else None,
                trunk_tip.value == resolved,
            )
        )
    if label == "open":
        occupied = (
            (
                problem(
                    "LaneOccupied",
                    location.path if lane.get("path") else location.branch,
                    "The lane path or branch is occupied by something other than this lane.",
                    "Use a free feature id or remove the unrelated occupant yourself.",
                ),
            )
            if lane is not None
            and (
                lane.get("path") == "other"
                or (lane.get("path") is None and lane.get("branch") is not None)
            )
            else ()
        )
        admitted = checked(
            None,
            (
                *common,
                *occupied,
                *storage_defects(seen, lane is not None and lane.get("path") is None),
                *refused_defects((open_limit,)),
            ),
        )
        if isinstance(admitted, Refused):
            return admitted
        present = lane is not None and lane.get("path") == "worktree"
        permit = _open_permit(seen, open_limit, trunk.value, present, values)
        if isinstance(permit, Refused):
            return permit
        return Built(OpenPlan(location, trunk.value, present, permit.value))
    exists = _exists(lane, tool_name)
    if label == "rekey":
        admitted = checked(
            None,
            (
                *common,
                *refused_defects((exists,)),
                *rekey_checks(
                    values,
                    seen,
                    RekeyFacts(
                        lane_ok=isinstance(exists, Built),
                        trunk_tip_ok=isinstance(trunk_tip, Built),
                        adr_ok=isinstance(adr, Built),
                        key_valid=gate.key_valid,
                    ),
                    tool_name,
                ),
                *_previous(
                    values, gate, exists, seen.get("previous_ready", True), tool_name
                ),
            ),
        )
        return (
            admitted
            if isinstance(admitted, Refused)
            else Built(RekeyPlan(location, values["key"]))
        )
    admitted = checked(
        None,
        (
            *common,
            *refused_defects((exists,)),
            *compose_checks(
                seen,
                ComposeFacts(
                    lane_ok=isinstance(exists, Built),
                    trunk_tip_ok=isinstance(trunk_tip, Built),
                    adr_ok=isinstance(adr, Built),
                ),
                specs,
                tool_name,
            ),
        ),
    )
    return (
        admitted
        if isinstance(admitted, Refused)
        else Built(ComposePlan(location, trunk.value, trunk_tip.value))
    )
