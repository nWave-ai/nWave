"""The text of a request: the standing-block template with the card, the title and each section filled in."""

from __future__ import annotations

from nwexpress.domain.request_card import RequestCard
from nwexpress.domain.request_sections import RequestSections


PLACEHOLDERS = frozenset(
    {"card", "title", "scratch", "problem", "deliver", "decisions", "acceptance"}
)

DECLARED_LABEL = "Declared scratch folder: "


class RequestDocument:
    @staticmethod
    def declared_scratch(text: str) -> str | None:
        """The scratch folder the request declares, read from its one declared line; None when the request names none."""
        found = [
            line[len(DECLARED_LABEL) :].strip()
            for line in text.splitlines()
            if line.startswith(DECLARED_LABEL)
        ]
        return found[0] if len(found) == 1 else None

    @staticmethod
    def values(card: RequestCard, sections: RequestSections) -> dict[str, str]:
        """The text each standing-block placeholder is filled with; every declared name has one."""
        return {
            "card": card.text(),
            "title": sections.single_line("title"),
            "scratch": sections.single_line("scratch"),
            "problem": sections.body("problem"),
            "deliver": sections.body("deliver"),
            "decisions": sections.body("decisions"),
            "acceptance": sections.body("acceptance"),
        }
