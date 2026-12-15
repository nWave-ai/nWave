"""The refusal of a new packet that has no decision on the class of a finding at the review limit.

The rule itself (the minimum length, and when a decision is asked) is nwcore's, in nwcore.review.class_decision, and
the words that say it are nwcore's too, in nwcore.review.class_decision_words; nwdes uses the same ones. What stays here
is the nwexpress labels and the HOW line that names its own command; the decision is written on the packet of the next
candidate, so the reviewer reads it and the log keeps it. The labels and the HOW line are read from the generated module
configuration/wording_class_decision.py, whose source is wording/class_decision.toml.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.configuration.opt_out import opt_out_sentence
from nwcore.domain.configuration.common_keys import REVIEW_CLASS_DECISION
from nwcore.review.class_decision_words import class_decision_words
from nwexpress.configuration import wording_class_decision as words
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from nwcore.review.review_rounds import ReviewRounds


class ClassDecisionRefusal:
    @staticmethod
    def refusal(rounds: ReviewRounds, problems: list[str], example: str) -> Refusal:
        reader = words.DOCUMENT["reader"]
        what, why = class_decision_words(
            rounds,
            problems,
            subject=reader["subject"],
            reader_place=reader["reader_place"],
            lead=reader["lead"],
        )
        return Refusal(
            refusal_id=RefusalId.CHECK_FAILED,
            what=what,
            why=why,
            how=words.DOCUMENT["refusal"]["how"].format(example=example),
            opt_out=opt_out_sentence(REVIEW_CLASS_DECISION),
        )
