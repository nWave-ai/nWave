"""The voices a question row carries: the reviewer's question alone (review), or the reviewer's question together with the
producer's imperative of the same fact (both). A row with both voices names its producer obligation in do."""

from __future__ import annotations

from enum import StrEnum


class QuestionVoice(StrEnum):
    REVIEW = "review"
    BOTH = "both"
