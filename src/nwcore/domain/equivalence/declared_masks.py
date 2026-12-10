"""The masks the harness declares. Each one names the reason it exists and is applied to both sides of every comparison.

A mask reaches the text streams and the exception text only. The output tree is recorded as digests, so a file whose bytes
carry a masked value still differs. That limit is part of the contract, not an accident.
"""

from __future__ import annotations

import re

from nwcore.domain.equivalence.mask import Mask


CLOCK_PATTERN = (
    r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?"
)


def declared_masks(root: str) -> tuple[Mask, ...]:
    return (
        Mask(
            name="clock",
            reason="a timestamp is the present time, so two runs differ by it and by nothing else",
            pattern=CLOCK_PATTERN,
            replacement="<clock>",
        ),
        Mask(
            name="temporary path",
            reason="each run has its own temporary root, so the text of the root differs by run and by nothing else",
            pattern=re.escape(root),
            replacement="<root>",
        ),
    )
