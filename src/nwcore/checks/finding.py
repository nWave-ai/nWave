"""A finding a judge reports: the kind of the problem, the subject it concerns and short details. No sentence is carried."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Finding:
    kind: str
    subject: str
    details: str

    def __post_init__(self) -> None:
        for name in ("kind", "subject", "details"):
            value = getattr(self, name)
            if type(value) is not str or not value.strip():
                raise TypeError(
                    f"WHAT: Finding.{name} is {value!r}. WHY: a finding names its kind, its subject and its details as text, "
                    "and an empty field tells the person nothing. HOW: give Finding."
                    f"{name} a non-empty str."
                )
