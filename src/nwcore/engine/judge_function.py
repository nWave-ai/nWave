"""The type of a judge function: a function of the step's values that returns the findings it reports, each a value the caller
pairs with the judge's declared row. The engine names the type here so no engine module imports the checks package."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


JudgeFunction = Callable[[Any], tuple[Any, ...]]
