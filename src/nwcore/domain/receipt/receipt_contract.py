"""The contract of one receipt store: the path each subject's document is written to, and the layout that document takes.

The path is a template with one {subject} hole. location_of confines the interpolated path, not only the template: a subject
is one path segment, with no separator and no dot segment, and the location it yields must stay inside the store's folder.
A subject that fails either check has no location; location_of returns None rather than a path outside the folder.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.paths.local_path import local_path


if TYPE_CHECKING:
    from nwcore.domain.receipt.receipt_layout import ReceiptLayout


SUBJECT_HOLE = "{subject}"


@dataclass(frozen=True)
class ReceiptContract:
    path: str
    layout: ReceiptLayout

    def location_of(self, subject: str) -> str | None:
        if not _is_one_segment(subject):
            return None
        location = self.path.replace(SUBJECT_HOLE, subject)
        return location if local_path(location) else None


def _is_one_segment(subject: str) -> bool:
    return isinstance(subject, str) and "/" not in subject and local_path(subject)
