"""The lane configuration as nwdes reads it: the nwcore check of each lane key, with the source named as nwdes words it.

The checks live in nwcore (one copy each); this shell names the configuration the refusals come from.
"""

from collections.abc import Mapping

from nwcore.domain.lane.configuration import configuration


LANE_CONFIGURATION = "lane configuration"


def lane_configuration(config: Mapping[str, object]) -> tuple:
    """The results of the lane keys of a configuration read by nwdes, one per key."""
    return configuration(dict(config), LANE_CONFIGURATION)
