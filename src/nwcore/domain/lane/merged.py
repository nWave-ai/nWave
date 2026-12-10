"""The trunk commit an integration produced: the commit the root checkout holds after the merge."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Merged:
    commit: str
