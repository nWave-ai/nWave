"""The defects of every refused result among the given results, in the order given."""

from nwcore.domain.arguments.checks import exact, refused_by_value
from nwcore.result.defect import Defect
from nwcore.result.outcome import Refused


@refused_by_value
def refused_defects(results: tuple) -> tuple[Defect, ...]:
    checked = exact(results, tuple, "refused_defects", "results")
    return tuple(
        defect
        for result in checked
        if isinstance(result, Refused)
        for defect in result.defects
    )
