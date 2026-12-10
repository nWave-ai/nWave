from nwcore.domain.rigor.examine_limit import ExamineLimit
from nwcore.domain.rigor.plain_text import PlainText
from nwcore.examine.examine_level import ExamineLevel


def examine_level_named(examine: ExamineLimit, name: str) -> ExamineLevel:
    """The level the catalog holds under a validated name; any other name is a programming error."""
    level = examine.named(name)
    if level is None:
        raise ValueError(f"not an examine level: {PlainText.quoted(name)}")
    return level
