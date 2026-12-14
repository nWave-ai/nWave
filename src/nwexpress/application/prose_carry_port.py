"""The driven port of the application layer for carrying an accepted review over a change that needs no new round: a
prose-only change, or a fix of the form findings the review itself named.

The application decides what a carried review means for the gate; the infrastructure adapter reads the two commits and the
project's declared prose roots, and the composition root hands it to the application. Default is refusal: any failure to
read is a NotProseOnly with a reason, never an exception and never a silent pass.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.review.form_fix_only import FormFixOnly
    from nwcore.review.form_fix_site import FormFixSite
    from nwcore.review.not_form_fix_only import NotFormFixOnly
    from nwcore.review.not_prose_only import NotProseOnly
    from nwcore.review.prose_only import ProseOnly


class ProseCarryPort(Protocol):
    def carry(
        self, root: Path, home: Path, accepted: str, observed: str
    ) -> ProseOnly | NotProseOnly: ...

    def form_fix(
        self, root: Path, accepted: str, observed: str, sites: tuple[FormFixSite, ...]
    ) -> FormFixOnly | NotFormFixOnly: ...
