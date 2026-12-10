"""Every request sentence is mapped to promises that exist, or declared not testable with a reason.

The nwcore sentence-map kind decides every line and every uncovered sentence; this module holds the protocol tokens and
reads the words of the refusal from the generated module configuration/wording_sentence_coverage.py, whose source is
wording/sentence_coverage.toml.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.checks.kinds.sentence_map import SentenceMapSpec, decide_sentence_map
from nwexpress.configuration import wording_sentence_coverage as words
from nwexpress.domain.fault import Fault
from nwexpress.domain.judge_data import JudgeData
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from nwexpress.domain.field import Field
    from nwexpress.domain.request_sentences import RequestSentences


class SentenceCoverage:
    PROMISES = "promises"
    NOT_TESTABLE = JudgeData.NOT_TESTABLE

    def __init__(
        self,
        field: Field,
        sentences: RequestSentences,
        promise_ids: tuple[str, ...],
        minimum: int,
    ) -> None:
        self._field = field
        self._sentences = sentences
        self._promise_ids = promise_ids
        self._minimum = minimum

    def check(self, items: list[str]) -> None:
        spec = SentenceMapSpec(
            self._sentences.identifiers(),
            tuple(self._promise_ids),
            self.NOT_TESTABLE,
            self._minimum,
        )
        refused, problems, rejected, uncovered = decide_sentence_map(
            spec, tuple(items)
        ).value
        if refused:
            raise self._field.refuse(
                RefusalId.CHECK_FAILED,
                self._what(problems, uncovered),
                rejected=tuple(rejected),
                missing=tuple(uncovered),
                fault=Fault.COVERAGE,
            )

    def _problem_text(self, item: str, identifier: str, code: str, detail: str) -> str:
        return words.DOCUMENT["problem"][code].format(
            item=item, identifier=identifier, detail=detail
        )

    def _what(self, problems: tuple, uncovered: tuple) -> str:
        what = words.DOCUMENT["what"]
        invalid = what["invalid"].format(
            problems="; ".join(
                self._problem_text(item, identifier, code, detail)
                for item, identifier, code, detail in problems
            )
        )
        lacking = what["lacking"].format(
            sentences="; ".join(
                what["sentence"].format(
                    identifier=sentence.identifier, text=sentence.text
                )
                for sentence in (
                    self._sentences.find(identifier) for identifier in uncovered
                )
            )
        )
        return " | ".join(
            text
            for text in (invalid if problems else "", lacking if uncovered else "")
            if text
        )
