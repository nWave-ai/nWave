"""The request to open a lane: its name, the base revision it starts at, its source checkout and, for a destination layout,
the folder the worktree is made in, and the human's words that authorize an open at the open limit.

Every value is checked by its exact type before any text or path operation. of() checks raw values and returns the refusal
that names the first value that is not usable. A request built with its constructor is not checked at construction; the
open checks it first (checked()), so a hand-built record cannot bypass the boundary.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from nwcore.lane.open.lane_refused import LaneRefused
from nwcore.lane.open.records import is_path, safe_text
from nwcore.lane.open.refusal_kind import RefusalKind


@dataclass(frozen=True)
class OpenRequest:
    name: str
    base: str | None
    source: Path
    destination: Path | None = None
    words: object = None

    @classmethod
    def of(
        cls,
        name: object,
        base: object,
        source: object,
        destination: object = None,
        words: object = None,
    ) -> OpenRequest | LaneRefused:
        """The request built from raw values, or the refusal that names the first value that is not usable. The human's
        words are checked by the open limit decision of the flavour, which refuses a value that is not usable."""
        return _checked(name, base, source, destination, words)

    def checked(self) -> OpenRequest | LaneRefused:
        """This request with exact-type values, or the refusal that names the first value that is not usable."""
        return _checked(self.name, self.base, self.source, self.destination, self.words)


def _checked(
    name: object, base: object, source: object, destination: object, words: object
) -> OpenRequest | LaneRefused:
    if type(name) is not str:
        return LaneRefused(RefusalKind.NAME_NOT_TEXT, (("value", safe_text(name)),))
    if base is not None and type(base) is not str:
        return LaneRefused(RefusalKind.BASE_NOT_TEXT, (("value", safe_text(base)),))
    if not is_path(source):
        return LaneRefused(RefusalKind.SOURCE_NOT_PATH, (("value", safe_text(source)),))
    if destination is not None and not is_path(destination):
        return LaneRefused(
            RefusalKind.DESTINATION_NOT_PATH, (("value", safe_text(destination)),)
        )
    return OpenRequest(
        name=name,
        base=base,
        source=Path(source),
        destination=None if destination is None else Path(destination),
        words=words,
    )
