"""The values of one tier, readable only for the keys its view declares (ADR-CORE-003 D1.7).

With declared None every key is readable, as a plain mapping. Otherwise a read of an undeclared key raises
UndeclaredKeyRead, whether it is a lookup (`in`, `[]`) or a `get` with a default.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

from nwcore.configuration.undeclared_key_read import UndeclaredKeyRead


class DeclaredValues(Mapping):
    __slots__ = ("_declared", "_values")

    def __init__(self, values: Mapping[str, object], declared: frozenset[str] | None):
        self._values = MappingProxyType(dict(values))
        self._declared = declared

    def _check(self, key: str) -> None:
        if self._declared is not None and key not in self._declared:
            raise UndeclaredKeyRead(
                f"UndeclaredKeyRead: {key} is read by a view that does not declare it. "
                f"WHY: a key outside the view's declared reads answers with its default, silently. "
                f"HOW: list {key} in the reads of the verb or role that reads it (ADR-CORE-003 D1.7)."
            )

    def __getitem__(self, key: str) -> object:
        self._check(key)
        return self._values[key]

    def get(self, key: str, default: object = None) -> object:
        self._check(key)
        return self._values.get(key, default)

    def __contains__(self, key: object) -> bool:
        self._check(key)  # type: ignore[arg-type]
        return key in self._values

    def __iter__(self):
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)
