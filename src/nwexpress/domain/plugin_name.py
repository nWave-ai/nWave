"""The name of a plugin: one or more lowercase words joined by hyphens, such as refactor-flow.

The name is the plugin's identity in the project key, in the account folder and in every run record that names its plugin, so
the value refuses anything else at construction. A reader decides whether a text is a name with is_plugin_name before it builds
the value; the constructor is a second line of defence against a programming error and never runs on user input.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


_PATTERN = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")


def is_plugin_name(text: str) -> bool:
    return _PATTERN.fullmatch(text) is not None


@dataclass(frozen=True)
class PluginName:
    value: str

    def __post_init__(self) -> None:
        if not is_plugin_name(self.value):
            raise ValueError(f"not a plugin name: {self.value!r}")
