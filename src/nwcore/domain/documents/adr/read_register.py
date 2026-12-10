from __future__ import annotations

import re
from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.adr_entry import AdrEntry
from nwcore.domain.documents.adr.filename import parse_adr_filename
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.text.escaping import unescape
from nwcore.text.normalize import normalize


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.domain.documents.adr.adr_key import AdrKey
    from nwcore.domain.documents.adr.specs import AdrSpecs


def read_entry(specs: AdrSpecs, key: AdrKey, path: str, data: bytes) -> AdrEntry:
    try:
        text = data.decode("utf-8")
    except UnicodeError:
        return AdrEntry(key, path, data, None, "", "# " + key.text)
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    title = re.fullmatch(r"# (\S+) (.+)", lines[0])
    if title is None or unescape(title[1]) != key.text:
        return AdrEntry(key, path, data, None, "", "# " + key.text)
    if len(lines) < 2 or not re.fullmatch(
        rf"Status: ({specs.status_pattern})", lines[1]
    ):
        return AdrEntry(key, path, data, None, "", "Status:")
    status = lines[1][8:]

    def sections(index, names):
        if not names:
            return (
                () if not any(line.strip() for line in lines[index:]) else "end of file"
            )
        start = next(
            (
                position
                for position in range(index, len(lines))
                if lines[position].strip()
            ),
            len(lines),
        )
        heading = "## " + names[0]
        if start >= len(lines) or lines[start] != heading:
            return heading
        opening = next(
            (
                position
                for position in range(start + 1, len(lines))
                if lines[position].strip()
            ),
            len(lines),
        )
        fence = (
            re.fullmatch(r"(`{3,})text", lines[opening])
            if opening < len(lines)
            else None
        )
        if not fence or fence[1] not in lines[opening + 1 :]:
            return heading
        end = lines.index(fence[1], opening + 1)
        rest = sections(end + 1, names[1:])
        return (
            rest
            if isinstance(rest, str)
            else (normalize("\n".join(lines[opening + 1 : end])), *rest)
        )

    body = sections(2, specs.sections)
    return AdrEntry(
        key,
        path,
        data,
        None if isinstance(body, str) else (unescape(title[2]), *body),
        status,
        body if isinstance(body, str) else "",
    )


def read_adr(specs: AdrSpecs, files: Mapping[str, bytes]):
    entries = tuple(
        read_entry(specs, key, path, data)
        for path, data in files.items()
        for key in (parse_adr_filename(specs, path),)
        if key is not None
    )
    keys = tuple(dict.fromkeys(entry.key for entry in entries))
    return checked(
        entries,
        (
            Defect(
                f"AdrKeyClash: {key.text}",
                ", ".join(entry.path for entry in entries if entry.key == key),
                "Keep exactly one file for this ADR key.",
            )
            for key in keys
            if sum(entry.key == key for entry in entries) > 1
        ),
    )
