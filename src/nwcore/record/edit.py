"""The four edits a record takes: add, set, remove and replace the value at a path. Edit is their sum type."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Add:
    path: tuple[str | int, ...]
    value: object
    issued_prefix: str = ""
    counter: str = ""


@dataclass(frozen=True)
class Set:
    path: tuple[str | int, ...]
    value: object
    merge: bool = False


@dataclass(frozen=True)
class Remove:
    path: tuple[str | int, ...]
    at: int | None = None
    identity: str | None = None
    amendment: object = None


@dataclass(frozen=True)
class Replace:
    path: tuple[str | int, ...]
    value: object
    at: int | None = None
    identity: str | None = None
    children: tuple[str, ...] = ()


Edit = Add | Set | Remove | Replace
