"""Names bound at import whose modules load at their first use, so a path that uses none of them loads none.

The shell binds the modules and functions of every verb at import. A binding costs nothing; the module behind it
is imported the first time the code reads one of its attributes, and then only once. Help reads none of them, so
help does not pay for the verbs it does not print.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any


if TYPE_CHECKING:
    from collections.abc import Callable
    from types import ModuleType


class DeferredModule:
    """A module that is imported on its first attribute read and read through afterwards."""

    def __init__(self, name: str) -> None:
        self._name = name
        self._module: ModuleType | None = None

    def __getattr__(self, attribute: str) -> Any:
        if self._module is None:
            self._module = importlib.import_module(self._name)
        return getattr(self._module, attribute)


def deferred_function(name: str, attribute: str) -> Callable[..., Any]:
    """A function that is looked up in its module on its first call; the module loads at that call."""

    def call(*args: Any, **kwargs: Any) -> Any:
        return getattr(importlib.import_module(name), attribute)(*args, **kwargs)

    call.__name__ = attribute
    call.__qualname__ = attribute
    return call
