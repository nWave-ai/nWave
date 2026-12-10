"""What a projection prints with: the field wording the caller owns, the authored text its text slots name, and the identity of
the document its title names (none for a plain form)."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Any


if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True)
class RenderContext:
    wording: Any
    facts: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    identity: str | None = None
