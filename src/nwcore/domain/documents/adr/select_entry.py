from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nwcore.domain.documents.adr.adr_entry import AdrEntry
    from nwcore.domain.documents.adr.wording import AdrWording


def select_adr_entry(
    entries: Iterable[AdrEntry], key: str | None, directory: str, wording: AdrWording
) -> Built[AdrEntry] | Refused:
    """The register entry a ratification names; an absent or unknown key is refused."""
    if key is None:
        return checked(
            None,
            (
                Defect(
                    f"MissingFact: {wording.key_flag}",
                    "A ratification names the ADR it accepts, and no key was given.",
                    f"Pass {wording.key_flag} with the key of a Proposed ADR in "
                    + directory
                    + ", then rerun the same command.",
                ),
            ),
        )
    entry = next((entry for entry in entries if entry.key.text == key), None)
    if entry is None:
        return checked(
            None,
            (
                Defect(
                    "DanglingReference: " + key,
                    "No ADR file in " + directory + " holds this key.",
                    "Pass the key of an ADR file in "
                    + directory
                    + ", then rerun the command.",
                ),
            ),
        )
    return Built(entry)
