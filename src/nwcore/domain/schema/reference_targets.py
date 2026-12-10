"""The lookup units a reference is resolved against: the known identities, the slices and what failed to produce."""

from dataclasses import dataclass

from nwcore.result.defect import Defect


@dataclass(frozen=True)
class ReferenceTargets:
    """Lookup units retain failed producers rather than inventing empty namespaces."""

    known: frozenset[str]
    slices: tuple[str, ...] | None
    unproduced_kinds: tuple[str, ...] = ()
    blocked: frozenset[str] = frozenset()
    defects: tuple[Defect, ...] = ()
