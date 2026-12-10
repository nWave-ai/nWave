"""The refusal of a text that is not one document file name: what, why and how travel with it (pure)."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.result.defect import Defect


class InvalidDocumentName(ValueError):
    """Raised by the constructor of DocumentName for a text that is not one file name; carries what, why and how."""

    def __init__(self, defects: tuple[Defect, ...]) -> None:
        super().__init__("; ".join(defect.what for defect in defects))
        self.defects = defects
