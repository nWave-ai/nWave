"""The declared mutants of an approval, read from JSON, and the test identities they target.

Pure: bytes and identity outcomes in, decisions out. A mutant names a file, the text it replaces (old, which must
occur), the text that replaces it (new, which may be empty) and the identities it must make fail (targets).
"""

from __future__ import annotations

import json
from types import MappingProxyType
from typing import TYPE_CHECKING

from nwcore.junit.outcome_names import FAIL


if TYPE_CHECKING:
    from collections.abc import Mapping


MUTANT_FIELDS = frozenset(("path", "old", "new", "targets"))


def read_mutants(data: bytes | None) -> tuple[Mapping[str, object], ...] | None:
    """The declared mutants, or None when the bytes are not a JSON list of mutant objects."""
    if data is None:
        return None
    try:
        listed = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    if not isinstance(listed, list):
        return None
    mutants = []
    for item in listed:
        if not isinstance(item, dict) or set(item) != MUTANT_FIELDS:
            return None
        if not (
            isinstance(item["path"], str)
            and item["path"]
            and isinstance(item["old"], str)
            and item["old"]
            and isinstance(item["new"], str)
        ):
            return None
        targets = item["targets"]
        if not (
            isinstance(targets, list)
            and targets
            and all(isinstance(target, str) and target for target in targets)
        ):
            return None
        mutants.append(MappingProxyType(dict(item, targets=tuple(targets))))
    return tuple(mutants)


def untargeted(
    identities: Mapping[str, str], mutants: tuple[Mapping[str, object], ...]
) -> tuple[str, ...]:
    """The identities no declared mutant targets, in name order."""
    targeted = {target for mutant in mutants for target in mutant["targets"]}
    return tuple(
        sorted(identity for identity in identities if identity not in targeted)
    )


def unknown_targets(
    identities: Mapping[str, str], mutants: tuple[Mapping[str, object], ...]
) -> tuple[str, ...]:
    """The targets that name no identity the approval reported, in name order."""
    return tuple(
        sorted(
            {
                target
                for mutant in mutants
                for target in mutant["targets"]
                if target not in identities
            }
        )
    )


def survivors(
    mutant: Mapping[str, object], observed: Mapping[str, str] | None
) -> tuple[tuple[str, str | None], ...]:
    """The targets of one mutant that do not fail under it, with the outcome reported (None when
    absent). A mutant kills a target only by making it fail."""
    reported = observed or {}
    return tuple(
        (target, reported.get(target))
        for target in mutant["targets"]
        if reported.get(target) != FAIL
    )
