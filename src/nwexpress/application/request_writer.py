"""Decides the text of REQUEST.md. Every refusal is decided here, before anything is written, so a refused request writes nothing."""

from __future__ import annotations

from pathlib import Path

from nwcore.binding import Syntax
from nwexpress.application.bound_text import bound_text
from nwexpress.application.how_line import HowLine
from nwexpress.application.request_example import RequestExample
from nwexpress.domain.acceptance_domains import AcceptanceDomains
from nwexpress.domain.declared_test_changes import DeclaredTestChanges
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.request_card import RequestCard
from nwexpress.domain.request_document import PLACEHOLDERS, RequestDocument
from nwexpress.domain.request_sections import RequestSections
from nwexpress.domain.request_sentences import RequestSentences


class RequestWriter:
    def __init__(self, how: HowLine) -> None:
        self._how = how

    def plan(  # noqa: PLR0913
        self,
        *,
        card: str | None,
        sections: RequestSections,
        template: str,
        request_path: str,
        request_exists: bool,
        force: bool,
        domains_required: bool = False,
    ) -> str:
        """The text of REQUEST.md, or the refusal that stops it. Pure: it reads and writes nothing."""
        example = RequestExample.command(
            self._how, str(Path(request_path).parent), stdin=None
        )
        missing = (("card",) if card is None else ()) + sections.missing()
        if missing:
            raise Refusal(
                refusal_id=RefusalId.MISSING_FACT,
                what=f"the request is missing its {', '.join(missing)}",
                why="the board links a delivery to its cards only through the first line of REQUEST.md, and the executor cannot start without the other parts, so the verb writes nothing when one is missing",
                how=example,
            )
        if sections.scratch is not None and not sections.scratch.strip():
            raise Refusal(
                refusal_id=RefusalId.PART_INVALID,
                what="--scratch is given with an empty value",
                why="the request declares the scratch folder the executor and the owner use, and an empty value declares none, so the verb writes nothing",
                how=f"give the folder path, for example --scratch /tmp/lane-7/scratch, or leave --scratch out to declare the workspace's .scratch folder: {example}",
            )
        if sections.scratch is not None and "\n" in sections.scratch.strip():
            raise Refusal(
                refusal_id=RefusalId.PART_INVALID,
                what="--scratch holds more than one line",
                why="the request declares the scratch folder on one line, which the packet reads back for the reviewer",
                how=f"give the folder as one path, for example --scratch /tmp/lane-7/scratch: {example}",
            )
        parsed = RequestCard.parse(card or "")
        if parsed is None:
            raise Refusal(
                refusal_id=RefusalId.PART_INVALID,
                what=f"--card names {card!r}, which the board does not read",
                why="the board reads a card only when its id is t- followed by four or more digits, and several ids are separated by a comma",
                how=f"write each id as t-NNNN, for example --card t-0556: {example}",
            )
        if not sections.title_is_one_line():
            raise Refusal(
                refusal_id=RefusalId.PART_INVALID,
                what="--title holds more than one line",
                why="the title is the heading of the request, and a heading is one line",
                how=f"give the title on one line: {example}",
            )
        invalid = DeclaredTestChanges.invalid_lines(sections.test_changes or "")
        if invalid:
            raise Refusal(
                refusal_id=RefusalId.PART_INVALID,
                what=f"--test-changes holds {len(invalid)} line(s) with no glob, kind or reason: {' ; '.join(invalid)}",
                why="the reviewer judges each test change outside the declaration by its glob, its kind and its reason, so a line without one of them declares nothing the reviewer can read, and the verb writes nothing",
                how=f"write each line as GLOB, KIND and REASON separated by a vertical bar, for example tests/golden/greet.json | regenerate golden | the greeting text changed, then run request again: {example}",
            )
        text = bound_text(
            "templates/request.md",
            template,
            Syntax.SINGLE_BRACE,
            PLACEHOLDERS,
            RequestDocument.values(parsed, sections),
        )
        if domains_required:
            open_sentences = AcceptanceDomains.open_sentences(
                AcceptanceDomains.acceptance_part(
                    RequestSentences.from_text(text).sentences,
                    RequestSentences.from_text(sections.body("acceptance")).sentences,
                )
            )
            if open_sentences:
                raise AcceptanceDomains.refusal(open_sentences, example)
        if request_exists and not force:
            raise Refusal(
                refusal_id=RefusalId.ALREADY_EXISTS,
                what=f"{request_path} already holds a request",
                why="a request is replaced only on purpose, so an earlier request is never lost by accident",
                how=f"add --force to replace it: {example} --force",
            )
        return text
