"""Whether an observed value can be checked: the marker of an input the shell could not read, and a refusal, cannot."""

from nwcore.domain.schema.unavailable_input import UnavailableInput
from nwcore.result.outcome import Refused


def available(value: object) -> bool:
    return not isinstance(value, (UnavailableInput, Refused))
