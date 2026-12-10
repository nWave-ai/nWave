"""The root checkout an integration runs in: the repository root and the trunk branch it must hold."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Checkout:
    root: str
    branch: str
