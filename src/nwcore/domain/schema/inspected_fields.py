"""The field units of an input that was inspected: each may be unavailable in place of its value."""

from nwcore.record.record import Record


class InspectedFields(Record):
    """Field units of a refused input, potentially including unavailable leaves."""
