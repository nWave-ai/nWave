"""Runs a rule table over subjects and returns every rule that does not hold, in the order the subjects are given and then the table's order.

A rule applies to the subjects of its own scope and member. The runner decides; it never words a refusal. The caller lists
the subjects in the order it wants the failures reported and words each failure from its rule and facts. An empty tuple admits.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.flow.predicates.vocabulary import PREDICATES
from nwcore.domain.flow.rule_failure import RuleFailure


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nwcore.domain.flow.rule import Rule
    from nwcore.domain.flow.rule_subject import RuleSubject


def gate(
    rules: tuple[Rule, ...], subjects: Iterable[RuleSubject]
) -> tuple[RuleFailure, ...]:
    return tuple(
        RuleFailure(rule=rule, subject=subject)
        for subject in subjects
        for rule in rules
        if rule.scope == subject.scope
        and rule.member == subject.member
        and not _holds(rule, subject)
    )


def _holds(rule: Rule, subject: RuleSubject) -> bool:
    predicate = PREDICATES.get(rule.predicate)
    if predicate is None:
        raise ValueError(
            f"WHAT: the rule '{rule.id}' names the predicate '{rule.predicate}', which the closed vocabulary does not hold. "
            "WHY: a rule may check only a predicate the vocabulary decides. "
            "HOW: name a predicate of the vocabulary, or add the predicate with its second user."
        )
    return predicate(subject.facts, rule.args)
