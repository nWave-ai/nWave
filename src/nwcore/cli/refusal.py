"""The one printer of a refusal: its labelled lines WHAT, WHY and HOW, and its OPT-OUT line when it names a lever.

A tool chooses how a refusal reads, and the choice is an argument, not a second renderer: number labels the WHAT line
of the Nth defect of a list ("3. WHAT:"); flatten_lines turns each line break of a value into one space, so a value prints
on one line; one_line joins WHAT, WHY and HOW onto one line separated by ". ", the form the generator tools print. Every
value is printed as given otherwise. Each block ends with a line break.
"""

from __future__ import annotations

from nwcore.text.printed_line import flatten


def refusal_text(  # noqa: PLR0913 - each keyword is one choice the tool makes about how its refusal reads
    what: str,
    why: str,
    how: str,
    *,
    opt_out: str | None = None,
    number: int | None = None,
    flatten_lines: bool = False,
    refusal_id: str | None = None,
    one_line: bool = False,
) -> str:
    """The refusal as the text a tool writes to its error stream. A refusal id, when given, is the first word of its WHAT
    line, then a colon, as nwdes prints its refusals. A one_line refusal cannot carry an OPT-OUT line."""
    show = flatten if flatten_lines else _as_given
    head = "" if number is None else f"{number}. "
    named = "" if refusal_id is None else f"{refusal_id}: "
    if one_line:
        if opt_out is not None:
            raise ValueError("a one-line refusal cannot carry an OPT-OUT line")
        return f"{head}WHAT: {named}{show(what)}. WHY: {show(why)}. HOW: {show(how)}\n"
    lines = [
        f"{head}WHAT: {named}{show(what)}",
        f"WHY: {show(why)}",
        f"HOW: {show(how)}",
    ]
    if opt_out is not None:
        lines.append(f"OPT-OUT: {show(opt_out)}")
    return "".join(line + "\n" for line in lines)


def _as_given(text: str) -> str:
    return text
