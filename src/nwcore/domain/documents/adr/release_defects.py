from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.adr_defect import adr_defect
from nwcore.domain.documents.adr.superseded import Superseded


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nwcore.domain.documents.adr.adr_description import AdrDescription
    from nwcore.domain.documents.adr.specs import AdrSpecs


def release_defects(
    specs: AdrSpecs,
    register: Iterable[AdrDescription],
    released: frozenset[str],
    declared_before: frozenset[str],
):
    """Why a release cannot be admitted over this register.

    A release deletes a decision file, so it names only a decision this feature declared (or already
    released), and it never leaves a kept decision recording a supersession by a decision that is gone.
    `register` is the register as it is before the releases are taken out of it.
    """
    register = tuple(register)
    unpublished = tuple(
        adr_defect(
            "AdrReleaseUnpublished",
            entry.identity.text,
            "This ADR is in the register but this feature never declared it, so releasing it would delete a decision it does not own.",
            specs.wording.release_unpublished_how.format(key=entry.identity.text),
        )
        for entry in register
        if entry.identity.text in released - declared_before
    )
    dangling = tuple(
        adr_defect(
            "AdrReleaseDangling",
            entry.status.successor,
            f"ADR {entry.identity.text} is recorded as superseded by this released ADR, so it would name a decision that no longer exists.",
            specs.wording.release_dangling_how.format(key=entry.status.successor),
        )
        for entry in register
        if entry.identity.text not in released
        and isinstance(entry.status, Superseded)
        and entry.status.successor in released
    )
    return (*unpublished, *dangling)
