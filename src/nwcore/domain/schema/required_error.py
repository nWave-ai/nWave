"""The refusal kind a schema reports for an absent or invalid member."""

from enum import Enum


class RequiredError(Enum):
    MissingFact = "MissingFact"
    PartInvalid = "PartInvalid"
