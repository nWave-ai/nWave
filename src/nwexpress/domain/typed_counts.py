"""The counts a sentence states, such as '4 failed' or 'failed: 4', and whether one recorded run holds them.

A count is a number and a status word a test run reports, in one of two written forms. The number-first form: the number
before the word, with 'tests' or 'testcases' allowed between them ('4 failed', '4 tests passed', '4 failures'). The
word-first form: the word, a colon or an equals sign, then the number, read only where the words around the number say it
is a run count: the number ends the clause (end of text, a comma, a semicolon, a full stop, a closing bracket, 'and' or
'or'), or a test noun follows it ('tests', 'testcases', 'cases'), or another status count follows it. So 'failed: 4',
'passed=4 failed=2' and 'passed: 19 tests' are read, and 'passed: 2 files changed' and 'passed: 3 checks' are not.
Each status word is read under its one name: failure and failures as failed, error as errors. A sentence that states no
count has nothing to check here. A stated count is backed only when the run holds that number of that word; a word the run
does not report is not held.

Limits, by design: a number after the word with no separator ('passed 4'), a participle ('4 passing'), a fraction
('4 of 20 tests passed', read as 20 passed) and a count in another language are not recognised. A doubtful form is not
read: a miss costs less than a false claim.

Known limits, not fixed: the number-first form also reads a status word used as prose. 'Fixed step 4 failed to install',
'Retry 3 failed', '2 failed attempts' and '4 errors in the log' are read as counts; the sentence then goes to the 'not
backed' list unless the run holds those counts.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping


STATUS = r"passed|failed|failures?|errors?|skipped"
CANONICAL = {
    "passed": "passed",
    "failed": "failed",
    "failure": "failed",
    "failures": "failed",
    "error": "errors",
    "errors": "errors",
    "skipped": "skipped",
}
# A number before the word: not part of a word ('v4'), not after a separator ('passed=4 failed=2' reads two words).
NUMBER_FIRST = re.compile(
    rf"(?<![\w:=.])(\d+)\s+(?:(?:tests?|testcases?|test cases?)\s+)?({STATUS})\b",
    re.IGNORECASE,
)
# A number after the word, read only where the clause ends after it, a test noun follows, or another status count follows.
WORD_FIRST = re.compile(
    rf"\b({STATUS})\s*[:=]\s*(\d+)"
    rf"(?=\s*(?:$|[,;)\]]|\.(?:\s|$)|(?:and|or)\b|(?:tests?|testcases?|cases?)\b|(?:{STATUS})\b))",
    re.IGNORECASE,
)


class TypedCounts:
    @staticmethod
    def stated(sentence: str) -> tuple[tuple[int, str], ...]:
        """The (number, word) pairs the sentence states, in the order they are written.

        A number that a word-first form already states ('failed: 4 passed') is not read a second time.
        """
        found: list[tuple[int, int, str]] = []
        word_spans: list[tuple[int, int]] = []
        for match in WORD_FIRST.finditer(sentence):
            word_spans.append(match.span())
            found.append(
                (
                    match.start(),
                    int(match.group(2)),
                    CANONICAL[match.group(1).lower()],
                )
            )
        for match in NUMBER_FIRST.finditer(sentence):
            start = match.start(1)
            if any(low <= start < high for low, high in word_spans):
                continue
            found.append(
                (start, int(match.group(1)), CANONICAL[match.group(2).lower()])
            )
        return tuple((number, word) for _, number, word in sorted(found))

    @classmethod
    def backed(cls, sentence: str, recorded: Mapping[str, int]) -> bool:
        """True when every count the sentence states is the count the recorded run holds for its word."""
        return all(
            recorded.get(word) == number for number, word in cls.stated(sentence)
        )
