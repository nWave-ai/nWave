"""The judge functions the tool names: the public functions of nwexpress.application.judges, read at each call.

This is the only place that imports the judges module. The functions are read from the module's namespace, so a judge is
the function of its name and nothing else.
"""

from __future__ import annotations

import importlib
import inspect
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Callable


JUDGES_MODULE = "nwexpress.application.judges"


def judges_of_tool() -> dict[str, Callable[..., object]]:
    module = importlib.import_module(JUDGES_MODULE)
    return {
        name: value
        for name, value in vars(module).items()
        if not name.startswith("_") and inspect.isfunction(value)
    }
