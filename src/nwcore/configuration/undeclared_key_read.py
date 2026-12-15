"""The refusal of a read of a configuration key outside the view that reads it (ADR-CORE-003 D1.7).

It is a programming error, not a configuration defect: a verb or role resolved a key its declared reads do not list. The
read raises rather than answer with the default, so the missing entry fails at the first read.
"""

from __future__ import annotations


class UndeclaredKeyRead(LookupError):
    """A reading was asked for a key its view does not declare."""
