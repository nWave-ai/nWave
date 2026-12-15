"""The sentences of a request that say every, all, each, never and the like without naming the cases they cover.

A sentence with a quantifier covers a set of cases. A reviewer who does not know the set widens it, and each widening is a
new review round. The set is named in the sentence itself with a tag, `[domain: the refusals listed in design.md]`: what
the tag names is the domain; a case outside it is judged against the sentence and the repair scope, and is not part of it.
"""

from __future__ import annotations

import re

from nwcore.configuration.opt_out import opt_out_sentence
from nwcore.text.sentence import Sentence
from nwexpress.configuration.keys import REQUEST_DOMAINS
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


QUANTIFIERS = ("every", "all", "each", "any", "never", "always", "none", "whole")
QUANTIFIER = re.compile(r"\b(?:" + "|".join(QUANTIFIERS) + r")\b", re.IGNORECASE)
TAG = re.compile(r"\[domain:\s*[^\]\s][^\]]*\]", re.IGNORECASE)


class AcceptanceDomains:
    @staticmethod
    def acceptance_part(
        whole: tuple[Sentence, ...], acceptance: tuple[Sentence, ...]
    ) -> tuple[Sentence, ...]:
        """The sentences of the whole request that are the acceptance, under the request's own numbers.

        The acceptance is the block of the whole request whose texts equal the acceptance's own sentences. When the split of
        the whole differs from the split of the acceptance alone, the acceptance's own sentences are judged, numbered A1..An.
        """
        texts = [sentence.text for sentence in acceptance]
        for start in range(len(whole) - len(texts) + 1):
            if [
                sentence.text for sentence in whole[start : start + len(texts)]
            ] == texts:
                return whole[start : start + len(texts)]
        return tuple(
            Sentence(f"A{number}", sentence.text)
            for number, sentence in enumerate(acceptance, start=1)
        )

    @staticmethod
    def open_sentences(sentences: tuple[Sentence, ...]) -> tuple[Sentence, ...]:
        """The sentences that hold a quantifier as a whole word and no domain tag, in their order."""
        return tuple(
            sentence
            for sentence in sentences
            if TAG.search(sentence.text) is None
            and QUANTIFIER.search(sentence.text) is not None
        )

    @staticmethod
    def refusal(open_sentences: tuple[Sentence, ...], example: str) -> Refusal:
        named = "; ".join(
            f"{sentence.identifier} [{trigger_words(sentence.text)}] ({sentence.text[:60].strip()})"
            for sentence in open_sentences
        )
        return Refusal(
            refusal_id=RefusalId.CHECK_FAILED,
            what=f"{len(open_sentences)} acceptance sentence(s) say every, all, each, any, never, always, none or whole without a domain: {named}",
            why="such a sentence covers a set of cases, and a reviewer who does not know the set widens it, so each widening is another review round; the set named in the sentence is the domain, and a case outside it is judged against the sentence and the repair scope",
            how=f"write the set in each sentence as [domain: ...], for example 'Every refusal states WHAT [domain: the refusals listed in design.md]'; a sentence ends at a full stop or at the end of a line, so keep the tag on the line of the word and not on the next one; then run the request command again: {example}",
            opt_out=opt_out_sentence(REQUEST_DOMAINS),
        )


def trigger_words(text: str) -> str:
    """The quantifier words the sentence holds as whole words, lower case, in their order, without repeats."""
    return ", ".join(dict.fromkeys(word.lower() for word in QUANTIFIER.findall(text)))
