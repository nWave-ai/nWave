"""The name of one produced document: one file name inside the folder its kind resolves to (pure).

A name is a single path segment. The constructor refuses a name that is empty, the current or the parent folder, holds a
separator, or holds a line break or a NUL character, so an invalid DocumentName cannot be built by any caller. Of is the
refusal-returning form of the same check, for callers that take the result as a value.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.domain.location.invalid_document_name import InvalidDocumentName
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused


_SEPARATORS = ("/", "\\")
_BREAKS = ("\n", "\r", "\x00")
_WHY = (
    "a produced document is one file name inside its folder; a name with a folder part, a parent or current "
    "folder, a line break or no characters would not name a file of that folder"
)
_HOW = "pass one file name with no folder part, for example pricing-2026.md"


@dataclass(frozen=True)
class DocumentName:
    text: str

    def __post_init__(self) -> None:
        defects = _defects(self.text)
        if defects:
            raise InvalidDocumentName(defects)

    @classmethod
    def of(cls, text: str) -> Built[DocumentName] | Refused:
        """The name of the document, or the refusal with what, why and how when the text is not one file name."""
        try:
            return Built(cls(text))
        except InvalidDocumentName as error:
            return checked(None, error.defects)


def _defects(text: str) -> tuple[Defect, ...]:
    if text == "":
        return (Defect("PartInvalid: --name", "the name is empty; " + _WHY, _HOW),)
    if text in (".", "..") or any(sep in text for sep in _SEPARATORS):
        return (Defect(f"PartInvalid: --name {text!r}", _WHY, _HOW),)
    if any(character in text for character in _BREAKS):
        return (Defect(f"PartInvalid: --name {text!r}", _WHY, _HOW),)
    return ()
