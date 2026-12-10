"""Which revision a lane starts at: the request's base, or the tip of the trunk the flavour declares."""

from __future__ import annotations

from enum import Enum


class BaseRule(Enum):
    REQUEST = "request"
    TRUNK_TIP = "trunk-tip"
