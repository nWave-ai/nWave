"""The nwdes shell of lane admission: it reads the handoff and ADR formats, and passes the decided gates to the nwcore admission."""

from nwcore.domain.arguments.argument_refused import ArgumentRefused
from nwcore.domain.documents.adr.filename import parse_adr_filename
from nwcore.domain.lane.admit_lane import admit_lane
from nwcore.domain.lane.placement import LanePlacementRefused, lane_placement
from nwcore.domain.lane.prepare_facts import PrepareFacts
from nwcore.result.outcome import Built, Refused
from nwdes import documents, handoff
from nwdes.configuration.setting import LANE_CONFIGURATION


# The name of this tool in the messages of the lane checks: the shell passes it in, so nwcore names no tool.
TOOL = "nwdes"


def placed_relative(lanes_root, feature):
    """The lane folder relative to the repository root, under the configured lanes root. Raises LanePlacementRefused when
    the root or the feature cannot be placed, and a root that is not text is one of those refusals."""
    relative = lane_placement(lanes_root, feature)
    if isinstance(relative, ArgumentRefused):
        raise LanePlacementRefused(
            "lanes.root is not text",
            "the lanes root is a folder path inside the repository, so it is text",
            "declare lanes.root as a relative folder path such as lanes",
        )
    return relative


def integrate_remedy(root, feature):
    """The remedy an integration mismatch names: the two commands to rerun, for this repository root and feature."""
    return (
        "Inspect the trunk, rerun nwdes lane compose "
        f"--repo-root {root} --feature {feature}, then rerun nwdes lane integrate "
        f"--repo-root {root} --feature {feature} --expected EXPECTED "
        "--candidate CANDIDATE with the two values it prints."
    )


def _adr_key_valid(value):
    """Whether the value is the key of an ADR under the ADR format this tool injects into nwcore."""
    key = (
        parse_adr_filename(documents.ADR_SPECS, "ADR-" + value + ".md")
        if isinstance(value, str)
        else None
    )
    return key is not None and key.text == value


def _feature_valid(flags):
    """Whether the feature value is a valid feature id, read with the handoff's identifier rule."""
    return isinstance(handoff.build_scope("Feature", flags.get("feature")), Built)


def _previous_facts(inspection):
    """The previous handoff of the feature as the admission reads it: whether it was inspected, and its defects."""
    if inspection is None:
        return False, ()
    result = inspection.result
    return True, result.defects if isinstance(result, Refused) else ()


def prepare_lane(verb, flags, observed, inspection=None):
    """The admission of a lane verb: the shell's gates, then the nwcore admission decides."""
    inspected, defects = _previous_facts(inspection)
    facts = PrepareFacts(
        config_label=LANE_CONFIGURATION,
        root_flag="repo_root",
        feature_valid=_feature_valid(flags),
        key_valid=_adr_key_valid(flags.get("key")),
        inspected=inspected,
        inspection_defects=defects,
    )
    return admit_lane(verb, flags, observed, facts, documents.ADR_SPECS, TOOL)
