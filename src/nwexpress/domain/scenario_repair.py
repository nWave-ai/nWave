"""The printed repair of a scenario whose GIVEN or THEN is not concrete: that part becomes a placeholder, the rest stays.

The nwcore concrete-text kind decides concreteness, with the declared data of the judges; this type only writes the repaired
item. The placeholder names the content the tool cannot know, and the worked example is printed in the refusal text, never
in the printed command.
"""

from __future__ import annotations

from nwcore.checks.kinds.concrete_text import ConcreteSpec, decide_concrete
from nwexpress.domain.judge_data import JudgeData
from nwexpress.domain.scenario import Scenario


class ScenarioRepair:
    GIVEN_PLACEHOLDER = "GIVEN <concrete data>"
    THEN_PLACEHOLDER = "THEN <concrete observable result>"
    EXAMPLE = "SC1 | P1 | GIVEN the user name is 'Ann' today | WHEN greet('Ann') is called | THEN the result is 'Hello, Ann!'"

    @classmethod
    def concrete(cls, text: str, minimum: int) -> bool:
        """Whether a GIVEN or THEN text is concrete: at least minimum characters, with a digit, a quote or a literal word."""
        spec = ConcreteSpec(
            minimum, JudgeData.SCENARIO_QUOTES, JudgeData.SCENARIO_LITERALS
        )
        return decide_concrete(spec, text).value

    @classmethod
    def of(cls, item: str, minimum: int) -> str:
        """The item with each non-concrete GIVEN or THEN replaced by its placeholder; an item that does not parse is kept."""
        try:
            scenario = Scenario.parse(item)
        except ValueError:
            return item
        given = (
            f"GIVEN {scenario.given}"
            if cls.concrete(scenario.given, minimum)
            else cls.GIVEN_PLACEHOLDER
        )
        then = (
            f"THEN {scenario.then}"
            if cls.concrete(scenario.then, minimum)
            else cls.THEN_PLACEHOLDER
        )
        return f"{scenario.identifier} | {scenario.promise} | {given} | WHEN {scenario.when} | {then}"
