"""The brand of a rendered HTML page: its style sheet and its logo."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Brand:
    css: str
    logo: bytes
