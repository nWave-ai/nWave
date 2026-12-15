"""Every promise a request sentence maps to has at least one scenario; the refusal names each one without.

The nwcore scenario-gap kind decides the gaps; this module holds the words of the refusal.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.checks.kinds.scenario_gaps import ScenarioGapSpec, decide_scenario_gaps
from nwexpress.domain.fault import Fault
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.scenario import Scenario
from nwexpress.domain.sentence_coverage import SentenceCoverage


if TYPE_CHECKING:
    from nwexpress.domain.field import Field


class ScenarioCoverage:
    def __init__(
        self, field: Field, scenarios: list[str], sentence_map: list[str]
    ) -> None:
        self._field = field
        self._scenarios = scenarios
        self._sentence_map = sentence_map

    def check(self) -> None:
        covered = tuple(Scenario.parse(text).promise for text in self._scenarios)
        spec = ScenarioGapSpec(SentenceCoverage.NOT_TESTABLE, covered)
        gaps = decide_scenario_gaps(spec, tuple(self._sentence_map)).value
        if gaps:
            listing = "; ".join(
                f"{promise} (from {sentence})" for sentence, promise in gaps
            )
            raise self._field.refuse(
                RefusalId.CHECK_FAILED,
                f"promises mapped from request sentences have no scenario: {listing}",
                missing=tuple(dict.fromkeys(promise for _, promise in gaps)),
                fault=Fault.COVERAGE,
            )
