"""A defect that names the document path it refuses, and the identity kinds a fix could reuse."""

from dataclasses import dataclass

from nwcore.domain.schema.required_error import RequiredError
from nwcore.result.defect import Defect


@dataclass(frozen=True)
class ValueProblem(Defect):
    path: str
    id_kinds: tuple[str, ...] = ()


def invalid(
    path: str,
    why: str,
    missing: bool = False,
    id_kinds: tuple[str, ...] = (),
    *,
    how: str,
) -> ValueProblem:
    kind = RequiredError.MissingFact if missing else RequiredError.PartInvalid
    return ValueProblem(f"{kind.value}: {path}", why, how, path, id_kinds)
