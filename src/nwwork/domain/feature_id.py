"""A feature id: the name of its record, its lane folder and the suffix of its lane branch."""

from dataclasses import dataclass

from nwcore.identifier import is_identifier
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused


@dataclass(frozen=True)
class FeatureId:
    text: str

    def __post_init__(self) -> None:
        if not is_identifier(self.text):
            raise ValueError(f"not a feature id: {self.text!r}")


def feature_id(text: object) -> Built[FeatureId] | Refused:
    if isinstance(text, str) and is_identifier(text):
        return Built(FeatureId(text))
    return refuse(
        f"InvalidFeatureId: {text!r}",
        "A feature id names its record file, its lane folder and its lane branch, so it may "
        "use only lowercase letters, digits and hyphens.",
        "Choose an id such as login-page: lowercase letters, digits and hyphens only.",
    )
