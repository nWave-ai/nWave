"""The three printed forms of a projection, and the one assembly of sections in each.

A brief prints a title and sections at level two, separated by one newline. A plain form prints sections at level two with no
blank line after the heading, and a section without a heading prints its body alone. A block prints sections at the level
the caller names, each followed by a blank line. Each form is a function of its sections alone: no form reads a file or a
clock.
"""

from __future__ import annotations

from nwcore.text.escaping import escaped


BRIEF = "brief"
PLAIN = "plain"
BLOCK = "block"
FORMATS = (BRIEF, PLAIN, BLOCK)


def assemble(
    form: str,
    label: str,
    identity: str,
    sections: tuple[tuple[str | None, str], ...],
    level: int,
) -> str:
    if form == BRIEF:
        return f"# {label} brief: {escaped(identity)}\n\n" + "\n".join(
            _brief_section(heading, body) for heading, body in sections
        )
    if form == PLAIN:
        return "".join(_plain_section(heading, body) for heading, body in sections)
    if form == BLOCK:
        return "".join(
            _block_section(heading, body, level) for heading, body in sections
        )
    raise ValueError(f"unknown projection form {form!r}; the forms are {FORMATS}")


def _brief_section(heading: str | None, body: str) -> str:
    return body if heading is None else f"## {heading}\n\n{body}"


def _plain_section(heading: str | None, body: str) -> str:
    return body if heading is None else f"## {heading}\n{body}"


def _block_section(heading: str | None, body: str, level: int) -> str:
    return body if heading is None else "#" * level + f" {heading}\n\n{body}"
