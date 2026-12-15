"""The command bound the limits catalog holds, read where a command runs; a missing or damaged catalog is a refusal.

The catalog is the one source of the default and the ceiling (ADR-CORE-003 D1.6). The reader is nwcore's; this module
only turns its refusal into the tool's refusal, so no command runs on a number the catalog did not give.
"""

from __future__ import annotations

from nwcore.adapters.rigor.limits_catalog import LimitsCatalog
from nwcore.result.outcome import Refused
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


def catalog_command_bound():
    """The command bound of the catalog: its default and its ceiling."""
    loaded = LimitsCatalog.read()
    if isinstance(loaded, Refused):
        defect = loaded.defects[0]
        raise Refusal(
            refusal_id=RefusalId.CONFIGURATION_MALFORMED,
            what=defect.what,
            why=defect.why,
            how=defect.how,
        )
    return loaded.value.command_bound
