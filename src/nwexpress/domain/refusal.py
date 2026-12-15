"""A request that broke a rule: WHAT broke, WHY the rule exists, HOW to fix it."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.result.remedy import Remedy
    from nwexpress.domain.fault import Fault
    from nwexpress.domain.refusal_id import RefusalId


class Refusal(Exception):
    """Raised before anything is written. The HOW line is filled in by the application layer.

    Every refusal names its id (RefusalId): the first word of its WHAT line, and the fact that decides its exit code.
    A refusal of the api = 1 form carries a remedy: the parts of the fix (where, key, expected value). The application
    layer renders them into the HOW line. A legacy refusal carries none and keeps the HOW the application gives it.
    An opt_out is printed on its own line after HOW; it names the key of a lever and the word that allows the case.
    """

    def __init__(  # noqa: PLR0913 - one keyword per fact the refusal carries; every one is optional and keyword-only
        self,
        what: str,
        why: str,
        how: str | None = None,
        *,
        refusal_id: RefusalId,
        field: str | None = None,
        rejected: tuple[str, ...] = (),
        missing: tuple[str, ...] = (),
        fault: Fault | None = None,
        remedy: Remedy | None = None,
        opt_out: str | None = None,
    ) -> None:
        super().__init__(what)
        self.what = what
        self.why = why
        self.how = how
        self.refusal_id = refusal_id
        self.field = field
        self.rejected = rejected
        self.missing = missing
        self.fault = fault
        self.remedy = remedy
        self.opt_out = opt_out

    def with_how(self, how: str) -> Refusal:
        return Refusal(
            self.what,
            self.why,
            how,
            refusal_id=self.refusal_id,
            field=self.field,
            rejected=self.rejected,
            missing=self.missing,
            fault=self.fault,
            remedy=self.remedy,
            opt_out=self.opt_out,
        )

    def with_why(self, why: str) -> Refusal:
        """The same refusal with its WHY replaced: used to add the labelled example of an accepted form."""
        return Refusal(
            self.what,
            why,
            self.how,
            refusal_id=self.refusal_id,
            field=self.field,
            rejected=self.rejected,
            missing=self.missing,
            fault=self.fault,
            remedy=self.remedy,
            opt_out=self.opt_out,
        )

    def with_what(self, what: str) -> Refusal:
        """The same refusal with its WHAT replaced: used when a refusal of a replayed step must name the context it came from."""
        return Refusal(
            what,
            self.why,
            self.how,
            refusal_id=self.refusal_id,
            field=self.field,
            rejected=self.rejected,
            missing=self.missing,
            fault=self.fault,
            remedy=self.remedy,
            opt_out=self.opt_out,
        )
