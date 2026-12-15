"""The refusal factory nwcore's configuration readers call for a malformed tier (ADR-CORE-003 D2.2).

nwcore's readers take a factory that builds the refusal from its WHAT, WHY and HOW. A malformed configuration tier is
CONFIGURATION_MALFORMED in every tool, so nwexpress binds that id here, once, and hands this factory to each reader.

nwcore's defect text already begins with the id word ("ConfigurationMalformed: <source>: <key>"), which is the text nwdes
prints. The id is carried by RefusalId and printed as the first word of the WHAT line, so the leading word is removed here:
the WHAT line then reads exactly as nwdes prints it, with the id once.
"""

from __future__ import annotations

from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


_ID_PREFIX = f"{RefusalId.CONFIGURATION_MALFORMED.value}: "


def configuration_refusal(what: str, why: str, how: str) -> Refusal:
    return Refusal(
        refusal_id=RefusalId.CONFIGURATION_MALFORMED,
        what=what.removeprefix(_ID_PREFIX),
        why=why,
        how=how,
    )
