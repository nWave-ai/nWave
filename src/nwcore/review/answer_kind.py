"""The kind of a no answer: what the no is about, so the close can list the no answers by kind.

A behaviour no says the promised behaviour does not hold. A process-with-effect no says a step was skipped or not seen to
fail, and its effect is in the record. A form-report no says a form or report is wrong and the behaviour is not.
"""

from __future__ import annotations

from enum import StrEnum


class AnswerKind(StrEnum):
    BEHAVIOUR = "behaviour"
    PROCESS_WITH_EFFECT = "process-with-effect"
    FORM_REPORT = "form-report"
