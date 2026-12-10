from __future__ import annotations

import re
from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.adr_key import AdrKey


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.specs import AdrSpecs


def adr_filename(key: AdrKey) -> str:
    return f"ADR-{key.text}.md"


def ratification_filename(key: AdrKey) -> str:
    return f"ADR-{key.text}.ratification.json"


def parse_adr_filename(specs: AdrSpecs, name: str) -> AdrKey | None:
    match = re.fullmatch(
        r"ADR-(?:("
        + specs.prefix_pattern
        + r")-)?([0-9]{3,})(?:-[a-z0-9][a-z0-9-]*)?\.md",
        name,
    )
    return (
        AdrKey(match[1] or "", int(match[2])) if match and int(match[2]) > 0 else None
    )


def released_filename(key: AdrKey) -> str:
    return f"ADR-{key.text}.released.json"


def parse_released_filename(specs: AdrSpecs, name: str) -> AdrKey | None:
    """The key a release reservation file names; None for any other file name."""
    match = re.fullmatch(
        r"ADR-(?:(" + specs.prefix_pattern + r")-)?([0-9]{3,})\.released\.json", name
    )
    return (
        AdrKey(match[1] or "", int(match[2])) if match and int(match[2]) > 0 else None
    )
