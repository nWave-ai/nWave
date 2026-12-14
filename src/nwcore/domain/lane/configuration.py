"""The configuration of a lane: the trunk every lane begins from, the patterns of the disposable files and the ADR directory.

Each key is checked by the check nwcore declares for it. A value the shell could not read is not checked again: the shell
has already reported its defect. A refused lane setting names the configuration it was read from, given by the caller as
its source; its placeholders {key} and {source} are filled from the key and that source.
"""

from collections.abc import Callable

from nwcore.domain.arguments.checks import exact, exact_text, refused_by_value
from nwcore.domain.configuration.checks.directories import directory_reason
from nwcore.domain.configuration.checks.lanes import (
    open_limit_check,
    pattern_list,
    trunk_branch,
)
from nwcore.domain.configuration.common_keys import (
    ADR_DIRECTORY,
    LANES_DISPOSABLE,
    LANES_OPEN_LIMIT,
    LANES_OPEN_LIMIT_DEFAULT,
    LANES_TRUNK,
)
from nwcore.domain.lane.problem import problem
from nwcore.domain.location.common_locations import COMMON_LOCATIONS
from nwcore.domain.location.document_folder import document_folder, from_mapping
from nwcore.domain.schema.available import available
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused


@refused_by_value
def configuration(config: dict, source: str):
    """Retain one result per configuration key, including failed siblings."""
    values = exact(config, dict, "configuration", "config")
    named = exact_text(source, "configuration", "source")
    return tuple(
        _setting(key, value, values, named) if available(value) else None
        for key, value in (
            (LANES_TRUNK, values.get(LANES_TRUNK)),
            (LANES_DISPOSABLE, values.get(LANES_DISPOSABLE, ())),
            (ADR_DIRECTORY, values.get(ADR_DIRECTORY, _adr_folder(values))),
            (LANES_OPEN_LIMIT, values.get(LANES_OPEN_LIMIT, LANES_OPEN_LIMIT_DEFAULT)),
        )
    )


def _adr_folder(values: dict) -> str:
    """The ADR folder the documents root gives when adr.directory is not set: the adr document kind row, read here."""
    return document_folder(COMMON_LOCATIONS, "adr", from_mapping(values))


def _setting(key: str, value: object, config: dict, source: str) -> Built | Refused:
    if key == LANES_TRUNK and key not in config:
        return checked(
            None,
            (
                problem(
                    "LaneTrunkUndeclared",
                    key,
                    "The project has no declared trunk.",
                    "Create or update .nwave/config.json under the main worktree passed as "
                    '--repo-root, preserving other settings, with {"lanes": {"trunk": "BRANCH"}}. '
                    "Replace BRANCH with the repository's intended existing trunk branch "
                    "(for example main), then retry this lane command.",
                ),
            ),
        )
    if key == LANES_TRUNK:
        return _lane_setting(key, source, trunk_branch, value)
    if key == LANES_OPEN_LIMIT:
        return _lane_setting(key, source, open_limit_check, value)
    if key == LANES_DISPOSABLE:
        return _lane_setting(key, source, pattern_list, value)
    return checked(
        value,
        ()
        if directory_reason(value) is None
        else (
            problem(
                "ConfigurationMalformed",
                key,
                "The configuration value is not a repository-relative directory.",
                "Declare adr.directory as a repository-relative path.",
            ),
        ),
    )


def _lane_setting(
    key: str,
    source: str,
    check: Callable[[object], Built | Refused],
    value: object,
) -> Built | Refused:
    result = check(value)
    if isinstance(result, Refused):
        return checked(
            None,
            tuple(
                Defect(
                    f"ConfigurationMalformed: {source}: {key}",
                    defect.why,
                    (
                        defect.how
                        or f"Supply {key} with the declared configuration shape in {source}."
                    )
                    .replace("{key}", key)
                    .replace("{source}", source),
                )
                for defect in result.defects
            ),
        )
    return result
