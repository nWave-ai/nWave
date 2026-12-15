"""The class of a template hole: where its value comes from."""

from __future__ import annotations

from enum import Enum


class HoleClass(Enum):
    """SECTION is text a step produced, INPUT is an argument or location the caller passes, RESERVED is projected from a step."""

    SECTION = "section"
    INPUT = "input"
    RESERVED = "reserved"
