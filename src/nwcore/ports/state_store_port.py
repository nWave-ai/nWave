"""The state store port: the state one flow keeps for one run, read as a value and changed one admitted record at a time.

read returns the state the store holds. apply writes one admitted record in one exclusive session of the store and returns
the state after it. The state and the record are the flow's own types, so the port names no tool and no storage carrier; an
adapter decides how the records are kept.
"""

from __future__ import annotations

from typing import Protocol, TypeVar


S_co = TypeVar("S_co", covariant=True)
R_contra = TypeVar("R_contra", contravariant=True)


class StateStorePort(Protocol[S_co, R_contra]):
    def read(self) -> S_co: ...

    def apply(self, record: R_contra) -> S_co: ...
