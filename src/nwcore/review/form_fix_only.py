"""The change since an accepted review fixes the form findings and nothing else: every hunk lies near a cited line, and every
cited line was touched. The paths are those of the files the fix changed."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FormFixOnly:
    files: tuple[str, ...]
