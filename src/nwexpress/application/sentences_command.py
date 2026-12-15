"""The decisions of `nwexpress sentences`: the numbered sentences of a request's text, and the refusals when no request is named.

The text comes in as a value: the adapter reads the file, and the adapter prints the sentences. Each refusal names the input that is
missing, and its how line either names the real file or the real command the tool can run, never a placeholder.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.request_sentences import RequestSentences


if TYPE_CHECKING:
    from nwexpress.application.how_line import HowLine


def checked_sentences(text: str, file: str, how: HowLine) -> RequestSentences:
    sentences = RequestSentences.from_text(text)
    if not sentences.sentences:
        raise Refusal(
            refusal_id=RefusalId.DANGLING_REFERENCE,
            what=f"{file} holds no sentence",
            why="a request needs at least one sentence for its sentence map to cover",
            how=f"write the request's sentences into {file}, then run {how.command('sentences', '--request', file)}",
        )
    return sentences


def missing_request_refusal(how: HowLine) -> Refusal:
    """sentences names no request: neither --request nor the run options were given."""
    return Refusal(
        refusal_id=RefusalId.MISSING_FACT,
        what="sentences has no request to number: no --request FILE and no --feature and --repo-root of a run were given",
        why="sentences numbers the sentences of one request, and nothing in this call names which request this is",
        how=f"name the request file with --request and its path, or name the run with --feature and --repo-root; {how.command('sentences', '--help')} lists the options",
    )


def request_not_written_refusal(document: str, how: HowLine) -> Refusal:
    """The run has no REQUEST.md yet: the request verb writes it, and sentences numbers only what it wrote."""
    return Refusal(
        refusal_id=RefusalId.DANGLING_REFERENCE,
        what=f"the run holds no REQUEST.md at {document}",
        why="sentences numbers the request that the request verb writes, so the request must be written before it can be numbered",
        how=f"write the request from the lane first; {how.command('request', '--help')} lists the sections it needs and its checks",
    )
