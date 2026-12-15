"""The shell of `nwexpress document`: it reads the baseline, the kit, the review log and the cited paths, renders the requested
document through the brief renderer, persists it into the feature folder of the lane it runs in, and prints it.

The persisted file is the same text as the print. A checkout that is not a lane has no feature folder: the document is
printed and stderr says NOT WRITTEN with the reason. A refusal is raised before the print, so nothing is printed then.
The delivery's own record stays in the workspace.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING

from nwexpress.application.cited_paths import cited_paths
from nwexpress.infrastructure.baseline_store import BaselineStore
from nwexpress.infrastructure.kit_store import KitStore


if TYPE_CHECKING:
    from nwcore.adapters.head_read import HeadRead
    from nwcore.configuration import ConfigurationLocations
    from nwcore.domain.journal.journal import Journal
    from nwcore.mode import Mode
    from nwexpress.application.review_log_port import ReviewLogPort
    from nwexpress.domain.baseline import Baseline
    from nwexpress.infrastructure.candidate_reader import CheckoutAnswers
    from nwexpress.infrastructure.workspace import Workspace


def run_brief(  # noqa: PLR0913, PLR0917 - each argument is one declared input of the document
    arguments: object,
    workspace: Workspace,
    workflow: Mode,
    journal: Journal,
    home: Path,
    size: str | None,
    locations: ConfigurationLocations,
    review_log: ReviewLogPort,
    reads: CheckoutAnswers,
    head: HeadRead | None = None,
) -> int:
    """Persists and prints the requested brief document, the summary when no kind is named."""
    from nwcore.domain.documents.document_inputs import DocumentInputs
    from nwexpress.application import review_questions
    from nwexpress.application.brief_render import Briefer
    from nwexpress.application.feature_document import (
        NotPersisted,
        persist_document,
    )
    from nwexpress.application.rework import derives_accepted

    baseline = BaselineStore(workspace).read()
    kind = arguments.kind or "summary"
    findings = review_log.read(workspace)
    briefer = Briefer(
        workflow,
        baseline,
        KitStore(workspace).state(),
        DocumentInputs(
            journal=journal,
            findings=findings,
            facts=_cited_present(journal, workflow, baseline),
        ),
        review_derives=derives_accepted(
            findings,
            size,
            review_questions.lists_of_workspace(workspace),
            production=review_questions.production_of(workspace),
        ),
        reads=reads,
    )
    text = briefer.render(kind)
    outcome = persist_document(baseline, home, kind, text, locations, head)
    if isinstance(outcome, NotPersisted):
        print(f"NOT WRITTEN: {outcome.reason}", file=sys.stderr)
    else:
        print(f"WROTE {outcome.relative}", file=sys.stderr)
    print(text, end="")
    return 0


def _cited_present(
    journal: Journal, workflow: Mode, baseline: Baseline
) -> frozenset[str]:
    """The cited paths the delivery's repository holds now: the one place the brief reads the file system."""
    root = Path(baseline.top) if baseline.top else Path.cwd()
    return frozenset(
        path for path in cited_paths(workflow, journal) if (root / path).exists()
    )
