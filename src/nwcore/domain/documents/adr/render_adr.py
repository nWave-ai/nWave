from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.text.escaping import escaped
from nwcore.text.fence import fenced


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_key import AdrKey
    from nwcore.domain.documents.adr.specs import AdrSpecs


def render_adr(specs: AdrSpecs, key: AdrKey, row) -> bytes:
    return (
        f"# {escaped(key.text)} {escaped(row['title'])}\nStatus: {row['status']}\n\n"
        + "\n".join(
            f"## {name}\n\n{fenced(row[name.lower()])}" for name in specs.sections
        )
    ).encode("utf-8")
