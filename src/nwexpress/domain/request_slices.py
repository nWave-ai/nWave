"""The slices a request declares: the numbered items of its '## Slices' or 'Slices:' section, numbered 1..n in order.

A line under the section is a numbered slice, or the indented continuation of the slice before it. Any other line refuses
the list: a slice the reader cannot see would silently be left out of the plan. Pure: the caller reads the file.
"""

from __future__ import annotations

import re

from nwexpress.domain.slices_invalid import SlicesInvalid
from nwexpress.domain.slices_missing import SlicesMissing


SECTION = "## Slices"
HEADINGS = (SECTION, "Slices:")
_ITEM = re.compile(r"^(\d+)\.\s+(\S.*?)\s*$")


def declared_slices(text: str) -> tuple[str, ...]:
    body = _section_lines(text)
    if body is None:
        raise SlicesMissing(SECTION)
    titles: list[str] = []
    for raw in body:
        line = raw.rstrip()
        if not line.strip():
            continue
        item = _ITEM.match(line)
        if item is not None:
            number = int(item.group(1))
            if number != len(titles) + 1:
                raise SlicesInvalid(
                    f"expected slice {len(titles) + 1} but the list has slice {number}; "
                    "the slices are numbered 1 to n in order"
                )
            titles.append(item.group(2))
            continue
        if line[:1] in (" ", "\t") and titles:
            titles[-1] = f"{titles[-1]} {line.strip()}"
            continue
        raise SlicesInvalid(
            f"the line {line.strip()!r} is neither a numbered slice nor the continuation of one"
        )
    if not titles:
        raise SlicesInvalid("the section lists no numbered slice")
    return tuple(titles)


def _section_lines(text: str) -> list[str] | None:
    lines = text.splitlines()
    start = next(
        (index for index, line in enumerate(lines) if line.strip() in HEADINGS), None
    )
    if start is None:
        return None
    body: list[str] = []
    for line in lines[start + 1 :]:
        if line.startswith("#") and not line.startswith("###"):
            break
        body.append(line)
    return body
