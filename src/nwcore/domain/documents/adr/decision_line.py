"""One decision as the project overview shows it: read leniently for its own title and status, or the marker that it has none."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.text.escaping import unescape
from nwcore.text.normalize import normalize


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.adr_entry import AdrEntry
    from nwcore.domain.documents.adr.adr_key import AdrKey
    from nwcore.domain.documents.overview_wording import OverviewWording


@dataclass(frozen=True)
class DecisionLine:
    """One decision as the overview shows it; status is the file's own words."""

    key: AdrKey
    file: str
    title: str
    status: str


def _status_heading(line):
    """The value of a heading that names Status: '' for a bare one, None for any other line."""
    if not line.startswith("#"):
        return None
    text = line.lstrip("#").strip()
    if text == "Status":
        return ""
    if text.startswith("Status:"):
        return text[len("Status:") :]
    return None


def _decision_title(lines, wording: OverviewWording):
    heading = next((line[2:] for line in lines if line.startswith("# ")), None)
    if heading is None:
        return wording.not_stated
    identifier = wording.title_identifier.match(heading)
    title = unescape(heading[identifier.end() :] if identifier else heading).strip()
    return title or wording.not_stated


def _plain(text):
    return text.replace("*", "").strip()


def _status_paragraph(lines, index):
    """The Status section's paragraph after its heading: its lines stripped and joined by one space.

    The paragraph starts at the first text line after the heading and ends at the next blank
    line or heading; nothing after it is read.
    """
    start = next(
        (
            position
            for position in range(index + 1, len(lines))
            if lines[position].strip() and not lines[position].lstrip().startswith("#")
        ),
        None,
    )
    if start is None:
        return ""
    paragraph = []
    for line in lines[start:]:
        if not line.strip() or line.lstrip().startswith("#"):
            break
        paragraph.append(line.strip())
    return " ".join(paragraph)


def _decision_status(lines, wording: OverviewWording):
    for index, line in enumerate(lines):
        match = wording.status_line.fullmatch(line.strip())
        if match and _plain(match[1]):
            return _plain(match[1])
        heading = _status_heading(line.strip())
        if heading is None:
            continue
        if _plain(heading):
            return _plain(heading)
        paragraph = _plain(_status_paragraph(lines, index))
        if paragraph:
            return paragraph
    return wording.not_stated


def decision_line(entry: AdrEntry, wording: OverviewWording) -> DecisionLine:
    """Read a decision file leniently: its own title and status, or the marker that it has none."""
    lines = normalize(entry.data.decode("utf-8", errors="replace")).split("\n")
    return DecisionLine(
        entry.key,
        entry.path,
        _decision_title(lines, wording),
        _decision_status(lines, wording),
    )
