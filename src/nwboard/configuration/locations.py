"""The location table nwboard reads: the common rows and the nwboard rows, assembled once (ADR-CORE-003 A5 P15)."""

from nwboard.configuration.location_rows import NWBOARD_LOCATION_ROWS
from nwcore.domain.location.common_location_rows import COMMON_LOCATION_ROWS
from nwcore.domain.location.location_table import LocationTable


LOCATIONS = LocationTable.of(COMMON_LOCATION_ROWS, NWBOARD_LOCATION_ROWS)
