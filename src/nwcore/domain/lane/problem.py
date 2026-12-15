"""A lane defect: its kind and subject name it, and why and how say what failed and how to correct it."""

from nwcore.domain.arguments.checks import exact_text, refused_by_value
from nwcore.result.defect import Defect


@refused_by_value
def problem(kind: str, subject: str, why: str, how: str) -> Defect:
    return Defect(
        f"{exact_text(kind, 'problem', 'kind')}: {exact_text(subject, 'problem', 'subject')}",
        exact_text(why, "problem", "why"),
        exact_text(how, "problem", "how"),
    )
