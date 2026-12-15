from dataclasses import dataclass


@dataclass(frozen=True)
class HumanWords:
    """The words the human gave with --authorized-by, or None when no words were given."""

    text: object
