"""The version of a plugin: dotted digits, such as 1.0.0.

The version is pinned in the run record next to the plugin's name, so the value refuses any other text at construction. A reader
decides whether a text is a version with is_plugin_version before it builds the value.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


_PATTERN = re.compile(r"\d+(?:\.\d+)*")


def is_plugin_version(text: str) -> bool:
    return _PATTERN.fullmatch(text) is not None


@dataclass(frozen=True)
class PluginVersion:
    value: str

    def __post_init__(self) -> None:
        if not is_plugin_version(self.value):
            raise ValueError(f"not a plugin version: {self.value!r}")
