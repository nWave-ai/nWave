"""The lanes root the configuration names: the one owner of the default and of the text rule. Lane admission and the shell's
placement readers both call it, so no second copy decides the root."""

from nwcore.domain.arguments.checks import exact, refused_by_value
from nwcore.domain.configuration.common_keys import LANES_ROOT
from nwcore.domain.lane.placement import DEFAULT_LANES_ROOT
from nwcore.text.exact_text import ExactText
from nwcore.text.text_refusal import TextRefusal


@refused_by_value
def configured_lanes_root(config: dict) -> str:
    """The lanes root the configuration names. A value that is not text (absent, or left by a file that could not be read)
    is replaced by the default: the configuration defect that says so is already reported, and placement must not add a
    second refusal of the same value."""
    values = exact(config, dict, "configured_lanes_root", "config")
    admitted = ExactText.admit(values.get(LANES_ROOT))
    return DEFAULT_LANES_ROOT if isinstance(admitted, TextRefusal) else admitted.value
