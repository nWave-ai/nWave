"""The word of a person that a suite may run, bound to the suite's whole definition."""

from collections.abc import Mapping
from dataclasses import dataclass

from nwcore.examine.suites.declared_suite import DeclaredSuite


@dataclass(frozen=True)
class SuiteApproval:
    """A person's approval of one suite: its name, the digest of the definition approved, and the person's own words.

    It carries no time: an examination has no clock. The host records it; the examiner has no verb that carries it.
    """

    suite: str
    digest: str
    by: str

    def covers(self, suite: DeclaredSuite) -> bool:
        """Whether the person approved this very definition of this suite."""
        return self.suite == suite.name and self.digest == suite.digest

    def to_record(self) -> dict[str, str]:
        return {"suite": self.suite, "digest": self.digest, "by": self.by}

    @classmethod
    def of(cls, suite: DeclaredSuite, by: str) -> "SuiteApproval":
        return cls(suite.name, suite.digest, by)

    @classmethod
    def read(cls, raw: object) -> tuple["SuiteApproval", ...]:
        """The approvals a record holds; an entry that is not a complete approval is no approval."""
        if not isinstance(raw, list):
            return ()
        return tuple(
            cls(entry["suite"], entry["digest"], entry["by"])
            for entry in raw
            if isinstance(entry, Mapping)
            and all(
                isinstance(entry.get(key), str) for key in ("suite", "digest", "by")
            )
        )

    def replacing(
        self, held: tuple["SuiteApproval", ...]
    ) -> tuple["SuiteApproval", ...]:
        """The approvals held with this one in place of any other for the same suite."""
        return (*(other for other in held if other.suite != self.suite), self)
