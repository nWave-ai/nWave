from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AdrWording:
    """The flags, guidance and refusal texts of the tool that calls the ADR engine.

    The engine words no command, feature or design itself. dropped_how, release_dangling_how and
    release_unpublished_how are templates: their {key} is the key of the ADR concerned.
    """

    operator_flag: str
    key_flag: str
    accept_command: str
    status_guidance: str
    record_guidance: str
    wording_guidance: str
    dropped_why: str
    dropped_how: str
    immutable_how: str
    release_dangling_how: str
    release_unpublished_how: str
