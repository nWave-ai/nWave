"""The location table nwexpress reads: the common rows and the nwexpress rows, assembled once (ADR-CORE-003 A5 P15).

The feature row that nwexpress's child hangs from is nwdes's key row (feature); the table joins both tools' rows by name.
"""

from nwcore.domain.location.common_location_rows import COMMON_LOCATION_ROWS
from nwcore.domain.location.location_table import LocationTable
from nwdes.configuration.location_rows import NWDES_LOCATION_ROWS
from nwexpress.configuration.location_rows import NWEXPRESS_LOCATION_ROWS


LOCATIONS = LocationTable.of(
    COMMON_LOCATION_ROWS, NWDES_LOCATION_ROWS, NWEXPRESS_LOCATION_ROWS
)
