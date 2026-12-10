"""One declared public command."""

from dataclasses import dataclass


@dataclass(frozen=True)
class DeclaredCommand:
    """One public command a declaration names, with what runs for it: MODULE:FUNCTION or a path."""

    name: str
    target: str
