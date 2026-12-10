"""What a person typed for a new feature, before any rule has checked it: text only, nothing decided."""

from dataclasses import dataclass


@dataclass(frozen=True)
class FeatureDraft:
    feature: str
    title: str
    text: str
    epic: str | None
    size: str | None
    aliases: tuple[str, ...]
