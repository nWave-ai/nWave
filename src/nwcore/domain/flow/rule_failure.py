"""One rule of a rule table that does not hold for one subject: the row and the subject it failed on."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.flow.rule import Rule
    from nwcore.domain.flow.rule_subject import RuleSubject


@dataclass(frozen=True)
class RuleFailure:
    rule: Rule
    subject: RuleSubject
