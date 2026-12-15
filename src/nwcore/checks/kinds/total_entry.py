"""The safety net around every public entry point of the kinds and the registry.

Each entry point checks the exact type of every received object before it compares, looks up or measures it, so the
boundary is the last resort rather than the primary path. An exception an entry point still raises is returned as a
Finding that names the entry point and the exception type, never the received value. The boundary catches Exception
only, so interrupts and exits propagate.
"""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.diagnostic_subject import diagnostic_subject


if TYPE_CHECKING:
    from collections.abc import Callable


def total_entry(
    kind: str, entry: str
) -> Callable[[Callable[..., object]], Callable[..., object]]:
    def wrap(function: Callable[..., object]) -> Callable[..., object]:
        @functools.wraps(function)
        def guarded(*args: object, **kwargs: object) -> object:
            try:
                return function(*args, **kwargs)
            except Exception as error:
                return Finding(kind, entry, "raised " + diagnostic_subject(type(error)))

        return guarded

    return wrap
