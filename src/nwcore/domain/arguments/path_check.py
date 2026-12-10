"""The exact path admission of the lane's public functions: a value is a path only when its exact type is a pathlib path.

This module imports pathlib, so it is an effect adapter like nwcore.adapters.lane.hook_git; the pure modules of the lane never import it.
"""

from __future__ import annotations

from pathlib import Path, PosixPath, WindowsPath
from typing import cast

from nwcore.domain.arguments.checks import refuse
from nwcore.domain.arguments.type_name import type_name


def exact_path(value: object, function: str, parameter: str) -> Path:
    if type(value) is PosixPath or type(value) is WindowsPath:
        return cast("Path", value)
    refuse(function, parameter, type_name(value), "a pathlib path")
