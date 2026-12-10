"""Integration is admitted when trunk holds exactly the candidate commit the lane expects.

The remedy text names the commands to rerun; the shell that runs the tool composes it, so this core holds no tool wording.
"""

from nwcore.domain.arguments.checks import exact, exact_text, refused_by_value
from nwcore.domain.lane.candidate import Candidate
from nwcore.domain.lane.merged import Merged
from nwcore.domain.lane.problem import problem
from nwcore.result.checks import checked
from nwcore.result.outcome import Built, Refused


@refused_by_value
def integrated(
    candidate: Candidate, observed: str, remedy: str
) -> Built[Merged] | Refused:
    lane = exact(candidate, Candidate, "integrated", "candidate")
    trunk_tip = exact_text(observed, "integrated", "observed")
    how = exact_text(remedy, "integrated", "remedy")
    confirmed = checked(
        None,
        ()
        if trunk_tip == lane.tip
        else (
            problem(
                "IntegrationMismatch",
                trunk_tip,
                f"Observed trunk {trunk_tip}; expected candidate {lane.tip}.",
                how,
            ),
        ),
    )
    return confirmed if isinstance(confirmed, Refused) else Built(Merged(trunk_tip))
