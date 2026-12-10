"""A mode's configuration as data: the keys it declares, the namespaces it closes and the names it retired.

A table is read through its views. A view is the table restricted to the keys one command reads (ADR-CORE-003 D1.7),
so a damaged key the command does not read refuses nothing. A closed namespace refuses every key under it that the mode
does not declare, so a typing error is reported rather than silently ignored. An open namespace belongs to other
producers too, so its unknown keys are left alone. A retired name is an old spelling of a declared key; a file that
still holds it is refused with the declared name, because the old name is no longer read and its value would otherwise
be silently ignored.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nwcore.configuration.config_key import ConfigKey


@dataclass(frozen=True)
class ConfigurationMode:
    name: str
    keys: tuple[ConfigKey, ...]
    closed: tuple[str, ...] = ()
    retired: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        names = tuple(key.name for key in self.keys)
        if len(set(names)) != len(names):
            duplicated = sorted({name for name in names if names.count(name) > 1})
            raise ValueError(f"mode {self.name} declares a key twice: {duplicated}")
        for old, new in self.retired:
            if old in names:
                raise ValueError(f"mode {self.name} retires a key it declares: {old}")
            if new not in names:
                raise ValueError(
                    f"mode {self.name} renames {old} to {new}, which it does not declare"
                )

    def key(self, name: str) -> ConfigKey | None:
        return next((key for key in self.keys if key.name == name), None)

    def declared_under(self, namespace: str) -> tuple[str, ...]:
        return tuple(
            key.name for key in self.keys if key.name.startswith(namespace + ".")
        )

    def view(self, reads: Iterable[str]) -> ConfigurationMode:
        """The table restricted to the keys one command reads; a name the table does not declare is a programming error."""
        wanted = frozenset(reads)
        undeclared = sorted(wanted - {key.name for key in self.keys})
        if undeclared:
            raise ValueError(
                f"mode {self.name} declares no key {', '.join(undeclared)} to read"
            )
        if self.closed:
            raise ValueError(
                f"mode {self.name} closes a namespace, so it has no view; it is read whole"
            )
        return ConfigurationMode(
            name=self.name,
            keys=tuple(key for key in self.keys if key.name in wanted),
            retired=tuple((old, new) for old, new in self.retired if new in wanted),
        )
