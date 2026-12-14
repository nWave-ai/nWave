"""How long a declared command or suite may run before the examination ends it."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Timeout:
    """A whole number of seconds from one to the largest an examination admits; the one owner of those numbers."""

    seconds: int

    MAXIMUM = 7200
    COMMAND_DEFAULT = 60
    SUITE_DEFAULT = 1800

    def __post_init__(self) -> None:
        """A Timeout that problem refuses cannot be built: a caller that skips the check is a programming error."""
        problem = Timeout.problem(self.seconds)
        if problem is not None:
            raise ValueError(
                f"WHAT: a Timeout was built from {self.seconds!r}. WHY: {problem}; only a whole number of seconds from 1 "
                f"to {Timeout.MAXIMUM} is a timeout. HOW: check the value with Timeout.problem first, or read it from the "
                "declaration, which refuses it by name."
            )

    @classmethod
    def problem(cls, value: object) -> str | None:
        """Why a declared timeout is not admitted, or None when it is a whole number of seconds in range."""
        if isinstance(value, bool) or not isinstance(value, int):
            return f"the timeout {value!r} is not a whole number of seconds"
        if not 1 <= value <= cls.MAXIMUM:
            return f"the timeout {value} is outside 1 to {cls.MAXIMUM} seconds"
        return None

    @classmethod
    def declared(cls, value: int | None, default: int) -> "Timeout":
        """The timeout a declaration wrote, or the default when it wrote none. The value was checked by problem."""
        return cls(default if value is None else value)

    @property
    def phrase(self) -> str:
        """The timeout as a person reads it: 1 second, 60 seconds."""
        return f"{self.seconds} second" + ("" if self.seconds == 1 else "s")
