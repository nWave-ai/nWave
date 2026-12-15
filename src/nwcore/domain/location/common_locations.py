"""The common location table, assembled once for the nwcore readers that need only the common rows (ADR-CORE-003 A5 P15).

A tool's table is LocationTable.of over these common rows and its own rows; the common rows are the same objects in both.
"""

from nwcore.domain.location.common_location_rows import COMMON_LOCATION_ROWS
from nwcore.domain.location.location_table import LocationTable


COMMON_LOCATIONS = LocationTable.of(COMMON_LOCATION_ROWS)
