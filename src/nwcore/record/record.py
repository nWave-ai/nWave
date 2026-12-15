"""An immutable mapping of named members: the value every typed document of the core is built from."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any


@dataclass(frozen=True, init=False)
class Record(Mapping):
    _index: Mapping

    def __init__(self, entries: Iterable[tuple[Any, Any]] = ()) -> None:
        object.__setattr__(self, "_index", MappingProxyType(dict(entries)))

    def __getitem__(self, key):
        return self._index[key]

    def __iter__(self):
        return iter(self._index)

    def __len__(self):
        return len(self._index)

    def __contains__(self, key):
        return key in self._index

    def get(self, key, default=None):
        return self._index.get(key, default)

    def items(self):
        return self._index.items()

    def values(self):
        return self._index.values()

    def __getattr__(self, key):
        try:
            return self[key]
        except KeyError as error:
            raise AttributeError(key) from error
