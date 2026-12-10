"""Replace the value at a path of a record or a tuple, returning the updated copy; nothing is mutated.

A missing list position refuses with the defect the caller supplies, so the wording of the refusal stays with the caller.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from nwcore.record.empty import EMPTY
from nwcore.record.record import Record
from nwcore.result.outcome import Refused
from nwcore.result.refusal import Refusal


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.result.defect import Defect


def replace_at(
    data,
    path: tuple[str | int, ...],
    transform: Callable[[object], object],
    dangling: Defect,
):
    if not path:
        return transform(data)
    key, *rest = path
    if isinstance(key, int):
        if not isinstance(data, tuple) or key >= len(data):
            return Refused(Refusal(dangling))
        value = replace_at(data[key], tuple(rest), transform, dangling)
        return (
            value
            if isinstance(value, Refused)
            else (*data[:key], value, *data[key + 1 :])
        )
    current = data if isinstance(data, Mapping) else EMPTY
    value = replace_at(current.get(key, EMPTY), tuple(rest), transform, dangling)
    return (
        value
        if isinstance(value, Refused)
        else Record((*((k, v) for k, v in current.items() if k != key), (key, value)))
    )
