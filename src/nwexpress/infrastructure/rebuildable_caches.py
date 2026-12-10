"""The disposable patterns the configuration declares for reclaim: lanes.disposable of the effective configuration.

The built-in rebuildable rules live in nwcore (nwcore.adapters.lane.rebuildable_rules), one data file for every lane verb. The
patterns are read by the engine reader (nwcore) with the nwdes declared mode: the repository file wins over the global one,
and the mode validates every value. A configuration that cannot be read declares nothing: the caller then judges with the
built-in rules alone, and the note it gets says so in WHAT, WHY and HOW form.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.configuration.tiers import GLOBAL, REPOSITORY
from nwexpress.domain.nwdes_source import nwdes_module


if TYPE_CHECKING:
    from pathlib import Path


FALLBACK = "reclaim judges ignored paths with the built-in rules alone"


@dataclass(frozen=True)
class DeclaredPatterns:
    patterns: tuple[str, ...]
    note: str | None


def load_declared_patterns(main: Path, home: Path) -> DeclaredPatterns:
    """lanes.disposable of the effective configuration of the main checkout; when it cannot be read, the patterns are
    none and the note is the printable WHAT, WHY and HOW lines of the degraded decision."""
    from nwcore.configuration import ConfigurationLocations, read_tiers, resolve_value

    keys = nwdes_module("nwdes.configuration.keys")
    table = nwdes_module("nwdes.configuration.mode").NWDES_TABLE
    # Reclaim validates the whole nwdes table, as it always has: a damaged key of any name degrades its note. The
    # verb views of ADR-CORE-003 D1.7 apply to nwdes verbs; this declared-pattern reader is not one of them.
    readings = read_tiers(
        table,
        ConfigurationLocations.of(main, home=home),
        (GLOBAL, REPOSITORY),
    )
    defects = tuple(defect for reading in readings for defect in reading.defects)
    if defects or any(reading.unknown for reading in readings):
        return DeclaredPatterns(
            (),
            _unreadable(
                "; ".join(defect.what for defect in defects)
                or "the configuration file could not be read",
                " ".join(defect.why for defect in defects),
                " ".join(defect.how for defect in defects),
            ),
        )
    absent = object()
    declared = resolve_value(readings, keys.LANES_DISPOSABLE, absent)
    if declared is absent:
        return DeclaredPatterns(
            (),
            f"note: no configuration declares lanes.disposable, so {FALLBACK}",
        )
    if not isinstance(declared, (tuple, list)):
        return DeclaredPatterns(
            (),
            _unreadable(
                "lanes.disposable is not a list of pattern strings",
                "the declared patterns have a shape that reclaim does not read",
                "set lanes.disposable in .nwave/config.json to a list of non-empty pattern strings",
            ),
        )
    return DeclaredPatterns(tuple(declared), None)


def _unreadable(what: str, why: str, how: str) -> str:
    """The degraded-decision note: one header line, then WHAT, WHY and HOW, each on its own line."""
    reason = (
        (f"{why.rstrip('.')}. " if why else "")
        + "Reclaim cannot prove a path disposable from the project's declaration, so it falls back to the built-in rules alone."
    )
    remedy = f"{how.rstrip('.')}, then run reclaim again."
    return "\n".join(
        (
            f"note: lanes.disposable could not be read, so {FALLBACK}",
            f"WHAT: {what}",
            f"WHY: {reason}",
            f"HOW: {remedy}",
        )
    )
