from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from nwcore.domain.documents.adr.wording import AdrWording


@dataclass(frozen=True)
class Ratifier:
    """The operator who decides a ratification: a non-blank name, built through `of`."""

    name: str

    @classmethod
    def of(cls, name: str | None, wording: AdrWording) -> Built[Ratifier] | Refused:
        if name is None:
            return checked(
                None,
                (
                    Defect(
                        f"MissingFact: {wording.operator_flag}",
                        "A ratification records the operator who decided it, and no operator was given.",
                        f"Pass {wording.operator_flag} with the operator's name, then rerun the same {wording.accept_command} command.",
                    ),
                ),
            )
        if not name.strip():
            return checked(
                None,
                (
                    Defect(
                        f"PartInvalid: {wording.operator_flag}",
                        "The operator's name is blank; a ratification with no name records no decision.",
                        f"Pass {wording.operator_flag} with the operator's name rather than an empty value, then rerun the same {wording.accept_command} command.",
                    ),
                ),
            )
        return Built(cls(name))
