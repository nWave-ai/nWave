"""Whether the shell produced an observation under a name, and its value can be checked."""

from nwcore.domain.arguments.checks import exact, exact_text, refused_by_value
from nwcore.domain.schema.available import available


@refused_by_value
def produced(observed: dict, name: str) -> bool:
    values = exact(observed, dict, "produced", "observed")
    key = exact_text(name, "produced", "name")
    return key in values and available(values[key])
