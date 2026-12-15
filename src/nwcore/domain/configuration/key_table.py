"""The one key table: the rows of the common keys and of each tool, assembled into the ConfigKey values the reader uses.

KeyTable.of decides whether a set of rows is a valid declaration. A declaration that is not valid is a programming error:
it raises ValueError naming every defect in one pass (ADR-CORE-003 D1.1). A valid table binds each row's vocabulary check
to the catalog entry the row names, and gives the reader one ConfigKey per row.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING

from nwcore.configuration.config_key import OUTSIDE_POLICIES, PARENT_POLICIES, ConfigKey
from nwcore.configuration.tiers import ALL_TIERS
from nwcore.domain.configuration.check_vocabulary import VOCABULARY
from nwcore.result.outcome import Refused


if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from nwcore.domain.configuration.check_spec import CheckSpec
    from nwcore.domain.configuration.key_row import KeyRow
    from nwcore.result.outcome import Built


def _entry_reader(
    limits: Callable[[], Built | Refused], name: str | None
) -> Callable[[], object]:
    """The catalog entry a row names, read when its check runs; a missing or damaged catalog gives its own refusal."""
    if name is None:
        return lambda: None

    def entry() -> object:
        resolved = limits()
        if isinstance(resolved, Refused):
            return resolved
        return getattr(resolved.value, name)

    return entry


def _row_defects(row: KeyRow, spec: CheckSpec | None) -> list[str]:
    name = row.name
    segments = name.split(".") if isinstance(name, str) else [""]
    defects: list[str] = []
    if not all(segments):
        defects.append(f"{name!r} is not a dotted key name with non-empty segments")
    if spec is None:
        defects.append(
            f"{name} names the check {row.check!r}, which the vocabulary does not hold"
        )
    elif spec.limits != row.limits:
        defects.append(
            f"{name} names limits {row.limits!r}, but its check {row.check!r} reads {spec.limits!r}"
        )
    if not (isinstance(row.tiers, frozenset) and row.tiers and row.tiers <= ALL_TIERS):
        defects.append(f"{name} declares tiers outside scope, repository and global")
    if row.outside_tiers not in OUTSIDE_POLICIES:
        defects.append(
            f"{name} declares an unknown outside policy {row.outside_tiers!r}"
        )
    if row.non_object_parent not in PARENT_POLICIES:
        defects.append(
            f"{name} declares an unknown parent policy {row.non_object_parent!r}"
        )
    return defects


def _declare(
    row: KeyRow,
    vocabulary: Mapping[str, CheckSpec],
    limits: Callable[[], Built | Refused],
    defects: list[str],
) -> ConfigKey | None:
    """The ConfigKey of one row, or None when the row is not valid. Its defects are appended to defects."""
    spec = vocabulary.get(row.check)
    row_defects = _row_defects(row, spec)
    if row_defects or spec is None:
        defects.extend(row_defects)
        return None
    entry = _entry_reader(limits, row.limits)
    if row.default is not None:
        resolved = entry()
        if not isinstance(resolved, Refused) and isinstance(
            spec.check(row.default, resolved), Refused
        ):
            defects.append(
                f"{row.name} default {row.default!r} is refused by its check {row.check!r}"
            )
            return None
    check = _checked_by(spec, entry)
    return ConfigKey(
        name=row.name,
        check=check,
        default=row.default,
        tiers=row.tiers,
        secret=row.secret,
        outside_tiers=row.outside_tiers,
        non_object_parent=row.non_object_parent,
        parent_why=row.parent_why,
        section=row.section,
    )


def _checked_by(spec: CheckSpec, entry: Callable[[], object]):
    def check(value: object):
        resolved = entry()
        if isinstance(resolved, Refused):
            return resolved
        return spec.check(value, resolved)

    return check


@dataclass(frozen=True)
class KeyTable:
    _keys: Mapping[str, ConfigKey]

    @classmethod
    def of(
        cls,
        *groups: Iterable[KeyRow],
        limits: Callable[[], Built | Refused],
        vocabulary: Mapping[str, CheckSpec] = VOCABULARY,
    ) -> KeyTable:
        """The table of every row of the groups; ValueError naming every defect when the declaration is not valid."""
        rows = [row for group in groups for row in group]
        defects: list[str] = []
        names = [row.name for row in rows]
        for name in sorted({name for name in names if names.count(name) > 1}):
            defects.append(f"{name} is declared by more than one row")
        keys: dict[str, ConfigKey] = {}
        for row in rows:
            key = _declare(row, vocabulary, limits, defects)
            if key is not None:
                keys[row.name] = key
        if defects:
            raise ValueError(
                "the configuration key table is not valid: " + "; ".join(defects)
            )
        return cls(MappingProxyType(keys))

    def key(self, name: str) -> ConfigKey:
        if name not in self._keys:
            raise ValueError(f"the configuration key table declares no key {name!r}")
        return self._keys[name]

    def keys(self, names: Iterable[str]) -> tuple[ConfigKey, ...]:
        return tuple(self.key(name) for name in names)
