"""The checks of the lanes keys: the trunk every lane begins from, the patterns of disposable lanes, and the root lanes are placed under."""

from nwcore.domain.arguments.argument_refused import ArgumentRefused
from nwcore.domain.configuration.common_keys import LANES_ROOT
from nwcore.domain.lane.placement import LanePlacementRefused, lanes_root_parts
from nwcore.lane.branch_name import branch_valid
from nwcore.paths.local_path import LINE_BOUNDARIES
from nwcore.result.checks import checked, refuse
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built


DEFAULT_HOW = ""


def trunk_branch(value: object, _limit: object = None):
    """The trunk is a single line that git accepts as a branch name: the stricter of the two checks the tools held."""
    if not (
        isinstance(value, str)
        and bool(value)
        and not any(character in LINE_BOUNDARIES for character in value)
    ):
        return refuse(
            "ConfigurationMalformed",
            "Expected a non-empty single-line branch string.",
            DEFAULT_HOW,
        )
    if branch_valid(value) is not True:
        return refuse(
            "ConfigurationMalformed",
            "The trunk is the branch every lane begins from, so it must be a branch name git accepts.",
            "Set {key} to an existing branch name, for example master.",
        )
    return Built(value)


def pattern_list(value: object, _limit: object = None):
    if not (
        isinstance(value, (list, tuple))
        and all(isinstance(pattern, str) and bool(pattern) for pattern in value)
    ):
        return refuse(
            "ConfigurationMalformed",
            "Expected a list of non-empty pattern strings.",
            DEFAULT_HOW,
        )
    return Built(tuple(value))


def open_limit_check(value: object, _limit: object = None):
    """The most lanes that may be open at once: a whole number of at least 1, never a bool, a float or a text."""
    if not (type(value) is int and value >= 1):
        return refuse(
            "ConfigurationMalformed",
            "The open limit is the number of lanes that may be open at once, a whole number of at least 1.",
            "Set {key} in {source} to a whole number of at least 1, such as 4.",
        )
    return Built(value)


def lanes_root_check(value: object, _limit: object = None):
    """The value of lanes.root when it is a folder path under the repository, or the defect that refuses it."""
    try:
        parts = lanes_root_parts(value)
    except LanePlacementRefused as refused:
        return checked(
            None,
            (
                Defect(
                    f"ConfigurationMalformed: {LANES_ROOT}", refused.why, refused.how
                ),
            ),
        )
    if isinstance(parts, ArgumentRefused):
        return checked(
            None,
            (
                Defect(
                    f"ConfigurationMalformed: {LANES_ROOT}",
                    "Expected a folder path, as text.",
                    "Declare lanes.root as a relative folder path such as lanes.",
                ),
            ),
        )
    return Built(value)
