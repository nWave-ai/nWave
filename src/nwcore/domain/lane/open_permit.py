from dataclasses import dataclass


@dataclass(frozen=True)
class OpenPermit:
    """The open is allowed. authorized is True only when the human's words were needed, that is at or above the limit."""

    authorized: bool
    words: str | None
