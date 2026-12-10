"""A flag that must hold a full commit id: absent, not a commit id, or the commit id it names."""

from nwcore.domain.arguments.checks import exact, exact_text, refused_by_value
from nwcore.domain.lane.flag import flag
from nwcore.lane.commit_identity import commit_valid


@refused_by_value
def commit_flag(flags: dict, name: str):
    values = exact(flags, dict, "commit_flag", "flags")
    key = exact_text(name, "commit_flag", "name")
    value = values.get(key)
    return flag(values, key, value is None or commit_valid(value) is True)
