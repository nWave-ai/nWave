"""Freeze a value for storage, admitting only a closed set of exact builtin types.

A value is admitted only when its exact type is None, bool, int, float, complex, str or bytes, or when it is a tuple, a
frozenset or a read-only mapping whose members are all admitted: no user-defined class is admitted, because a class can
always carry hidden shared state that a check could change. A list, set, mapping or bytearray is copied into the matching
frozen container, so the caller keeps no route to the stored value, and any other value is refused with a TypeError at
construction, naming its type.
"""

from collections.abc import Mapping
from types import MappingProxyType

from nwcore.result.defect import Defect


_PLAIN_TYPES = frozenset({type(None), bool, int, float, complex, str, bytes})


def freeze(value):
    if isinstance(value, Mapping):
        return MappingProxyType(
            {freeze(key): freeze(item) for key, item in value.items()}
        )
    if isinstance(value, (list, tuple)):
        return tuple(freeze(item) for item in value)
    if isinstance(value, (set, frozenset)):
        return frozenset(freeze(item) for item in value)
    if isinstance(value, bytearray):
        return bytes(value)
    if type(value) not in _PLAIN_TYPES:
        _refuse(value)
    return value


def _refuse(value) -> None:
    defect = Defect(
        what=f"value of type {type(value).__name__}",
        why="it is not a plain builtin value, and a user-defined class can carry hidden shared state that a check could change",
        how="pass plain data: str, int, tuple, a mapping",
    )
    raise TypeError(
        f"WHAT: {defect.what} is not admitted. WHY: {defect.why}. HOW: {defect.how}."
    )
