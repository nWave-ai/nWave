from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AdrRelease:
    """The ADR keys a design candidate releases now, released before by this feature, and reserved in the register.

    A reserved key is one whose release left a reservation file in the shared register folder: no feature may
    be numbered it again.
    """

    keys: tuple[str, ...] = ()
    prior: tuple[str, ...] = ()
    reserved: tuple[str, ...] = ()
