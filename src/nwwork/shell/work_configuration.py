"""Read the work record configuration of a repository: the repository file over the global file over the defaults.

The trunk has no default. A repository that declares none is refused, as nwdes refuses it (ADR-CORE-003 owner decision 3).
"""

from pathlib import Path

from nwcore.configuration import read_configuration
from nwcore.domain.configuration.common_keys import (
    LANES_OPEN_LIMIT,
    LANES_ROOT,
    LANES_TRUNK,
)
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwwork.configuration.keys import LANES_LAYOUT, WORK_DIRECTORY
from nwwork.configuration.mode import NWWORK_MODE
from nwwork.domain.configuration import Configuration
from nwwork.domain.layout import lane_root_defects, layout_in_effect


def read_work_configuration(root: Path, home: Path) -> Built[Configuration] | Refused:
    result = read_configuration(NWWORK_MODE, root, home, None)
    if isinstance(result, Refused):
        return result
    values = result.value.values
    trunk = values[LANES_TRUNK]
    defects = list(lane_root_defects(values[LANES_LAYOUT], values[LANES_ROOT]))
    if trunk is None:
        defects.insert(0, _undeclared_trunk())
    if defects:
        return checked(None, tuple(defects))
    return Built(
        Configuration(
            trunk=trunk,
            layout=layout_in_effect(values[LANES_LAYOUT], values[LANES_ROOT]),
            store_directory=values[WORK_DIRECTORY],
            open_limit=values[LANES_OPEN_LIMIT],
        )
    )


def _undeclared_trunk() -> Defect:
    return Defect(
        f"LaneTrunkUndeclared: {LANES_TRUNK}",
        "The project has no declared trunk, and a lane begins from the trunk.",
        'Declare lanes.trunk in .nwave/config.json at the repository root as an existing branch, for example {"lanes": {"trunk": "master"}}, then retry.',
    )
