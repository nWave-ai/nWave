"""A refresh that the receipt cannot make: the generated paths it does not cover. The receipt is kept, so a dependent check refuses."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UncoveredPath:
    paths: tuple[str, ...]
