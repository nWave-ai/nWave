"""An epic id: the name of its record and the first folder of a lane path built from the layout."""

from dataclasses import dataclass

from nwcore.identifier import is_identifier
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused


@dataclass(frozen=True)
class EpicId:
    text: str

    def __post_init__(self) -> None:
        if not is_identifier(self.text):
            raise ValueError(f"not an epic id: {self.text!r}")


def epic_id(text: object) -> Built[EpicId] | Refused:
    if isinstance(text, str) and is_identifier(text):
        return Built(EpicId(text))
    return refuse(
        f"InvalidEpicId: {text!r}",
        "An epic id names its record file and a folder of the lane path, so it may use only "
        "lowercase letters, digits and hyphens.",
        "Choose an id such as auth: lowercase letters, digits and hyphens only.",
    )
