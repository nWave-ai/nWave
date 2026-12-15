"""One configuration key as data: the row format of the key table (ADR-CORE-003 D1.1).

A row says how a key is read and holds no function. Its check is named, and the closed vocabulary (check_vocabulary)
gives the function. KeyTable.of decides whether a set of rows is valid; a row is never checked on its own.

Format decision, recorded for the architect (P3):
- name: dotted, with non-empty segments; declared once in the whole table.
- check: a name of the closed vocabulary. The vocabulary, not the row, decides what the value may be.
- default: the value the key takes when no tier sets it. None means "no default declared"; it is not checked.
  Any other default must pass its own check, or the table does not assemble.
- tiers: the tiers that may set the key (scope, repository, global); a non-empty subset of all three.
- limits: the catalog entry the check is built from ("review" or "examine"), or None. It must equal the limit the
  vocabulary entry reads, so a range is written once, in the catalog.
- secret: read from the global tier only, its refusals stated without the value.
- outside_tiers, non_object_parent, parent_why, section: the reader's policies, as ConfigKey declares them.

A row holds only strings, numbers, booleans, None and lists or tuples of those. It opens no file and reads no
environment, and it names no tool: a tool word belongs to the tool's own rows, never to nwcore's.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.configuration.config_key import REFUSE, REFUSE_EACH
from nwcore.configuration.tiers import ALL_TIERS


@dataclass(frozen=True)
class KeyRow:
    name: str
    check: str
    default: object = None
    tiers: frozenset[str] = ALL_TIERS
    limits: str | None = None
    secret: bool = False
    outside_tiers: str = REFUSE
    non_object_parent: str = REFUSE_EACH
    parent_why: str = ""
    section: bool = False
