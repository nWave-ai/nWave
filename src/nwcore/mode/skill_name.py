"""The name of one skill: a directory name under the skills root, never a path. Built only through of."""

from __future__ import annotations

import re
from dataclasses import dataclass

from nwcore.mode.legacy_refusal import legacy_refusal
from nwcore.result.outcome import Built, Refused


_DIRECTORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


@dataclass(frozen=True)
class SkillName:
    text: str

    def __str__(self) -> str:
        return self.text

    @classmethod
    def of(cls, text: str) -> Built[SkillName] | Refused:
        if _DIRECTORY.fullmatch(text):
            return Built(cls(text))
        return legacy_refusal(
            f"skill '{text}' must name one skill directory: letters, digits, '-' or '_', starting with a letter or digit"
        )
