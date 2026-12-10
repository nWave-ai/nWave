from nwcore.domain.rigor.examine_limit import ExamineLimit
from nwcore.examine.levels import examine_level_named


def describe_examine_level(examine: ExamineLimit, name: str) -> str:
    """The examinations and repair rounds a level grants: the text every surface prints."""
    return examine_level_named(examine, name).describe()


def examine_level_line(examine: ExamineLimit, name: str, source: str) -> str:
    """The examine level line: the name, where its value comes from, what it stands for."""
    return examine_level_named(examine, name).line(source)
