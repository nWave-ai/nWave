"""The value check of a recorded step: each parameter it declares holds one value of its kind, and the value is data a person
gave, not a placeholder the usage printed.

Admission decides the shape of a submission (given, repeated, missing). This owner decides the value: a text is one line,
a file reference names an existing file, and a value that still holds a printed placeholder such as <text of at least 1
characters> is refused, so a placeholder never becomes a recorded fact. The existence of a file is a capability the
caller passes in; this module reads no file.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from nwcore.mode.parameter_kind import ParameterKind
from nwcore.result.checks import checked
from nwcore.result.defect import Defect


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from nwcore.mode.mode import Mode
    from nwcore.result.outcome import Built, Refused


PLACEHOLDER = re.compile(r"<.*>")


def check_values(
    mode: Mode,
    step_id: str,
    values: Mapping[str, object],
    exists: Callable[[str], bool],
) -> Built[dict[str, str]] | Refused:
    step = mode.find(step_id)
    checked_values: dict[str, str] = {}
    defects: list[Defect] = []
    for declared in step.fields if step is not None else ():
        raw = values.get(declared.name)
        if not isinstance(raw, str):
            defects.append(
                _defect(
                    declared.name,
                    f"parameter '{declared.name}' is missing a value",
                    "a required parameter holds one value, and the handoff keeps that value under its name",
                    "give the parameter one value",
                )
            )
            continue
        # A field no tag declares is a one-line text value, as it was checked on the accepted tree (41f40bd57). Only a tag decides a kind.
        declared_kind = mode.kind_of(step_id, declared.name)
        kind = ParameterKind.TEXT if declared_kind is None else declared_kind
        if PLACEHOLDER.fullmatch(raw):
            defects.append(
                _defect(
                    declared.name,
                    f"parameter '{declared.name}' still holds the placeholder '{raw}'",
                    "a placeholder shows where a value goes, and it is not the value; recording it would store the placeholder as a fact",
                    "replace the placeholder with the value the person means",
                )
            )
        elif kind is ParameterKind.FILE and not exists(raw):
            defects.append(
                _defect(
                    declared.name,
                    f"parameter '{declared.name}' names no file: '{raw}' does not exist",
                    "a file parameter is the file the step is taken from, so a path that names no file cannot be recorded",
                    "give the path of an existing file",
                )
            )
        elif kind is ParameterKind.TEXT and ("\n" in raw or not raw.strip()):
            defects.append(
                _defect(
                    declared.name,
                    f"parameter '{declared.name}' is not one line of text",
                    "a short text parameter is one non-empty line, so the handoff holds one line per value",
                    "give the text in one line",
                )
            )
        checked_values[declared.name] = raw
    return checked(checked_values, defects)


def _defect(name: str, what: str, why: str, how: str) -> Defect:
    return Defect(what=what, why=why, how=how, origin=name)
