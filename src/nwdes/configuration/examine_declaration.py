"""The examine declaration nwdes reads from the committed configuration: the public prose patterns, one mode of its own.

The examine namespace is closed in this mode, so a key the examiner does not read is refused, as the committed
declaration has always been. Both keys are common keys: their rows, checks and words are nwcore's (ADR-CORE-003 D1.1).
"""

from nwcore.adapters.configuration.common_table import common_key_table
from nwcore.configuration import ConfigurationMode
from nwcore.domain.configuration import common_keys


COMMON = common_key_table()

EXAMINE_DECLARATION_MODE = ConfigurationMode(
    name="nwdes-examine-declaration",
    keys=(
        COMMON.key(common_keys.EXAMINE_PUBLIC),
        COMMON.key(common_keys.EXAMINE_LEVEL),
    ),
    closed=("examine",),
)
