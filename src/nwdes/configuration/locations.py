"""The location table nwdes reads: the common rows and the nwdes rows, assembled once (ADR-CORE-003 A5 P15)."""

from nwcore.domain.location.common_location_rows import COMMON_LOCATION_ROWS
from nwcore.domain.location.location_table import LocationTable
from nwdes.configuration.location_rows import NWDES_LOCATION_ROWS


LOCATIONS = LocationTable.of(COMMON_LOCATION_ROWS, NWDES_LOCATION_ROWS)
