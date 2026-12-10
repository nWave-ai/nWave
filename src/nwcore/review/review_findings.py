"""The findings of a published review record, under the owner of each."""

from __future__ import annotations

from nwcore.review.answer_finding import AnswerFinding
from nwcore.review.answers_of import answers_of
from nwcore.review.findings_of_answers import findings_of_answers


def review_findings(record, rows):
    """The findings of a published review record: one per no answer under the owner of its question, then one per
    danger-floor finding under the owner the reviewer named (ADR-CORE-004 A3, A29)."""
    return (
        *findings_of_answers(rows, answers_of(record)),
        *(
            AnswerFinding(
                question=f"F{number}",
                owner=row["owner"],
                locator=row["locator"],
                obligation=row["what"],
                observation=f"{row['floor']}: {row['why']} (observation {row['observation']})",
                remediation=row["how"],
            )
            for number, row in enumerate(record.get("findings", ()), 1)
        ),
    )
