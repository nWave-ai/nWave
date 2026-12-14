"""The shell of `nwexpress request`: it reads the four sections, asks the request writer for the document text, and writes it.

The request writes only into the run's decision folder, which lives in the lane. From a checkout other than the lane of a live run it
is refused with the same lane rule as prompt and record, before any write, and the line it prints runs from the lane.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwexpress.application.request_writer import RequestWriter
from nwexpress.domain.request_sections import SCRATCH_FOLDER, RequestSections
from nwexpress.domain.request_sentences import RequestSentences
from nwexpress.infrastructure.declared_tiers import request_domains_required
from nwexpress.infrastructure.request_files import RequestFile, RequestFiles
from nwexpress.infrastructure.section_reader import SectionReader


if TYPE_CHECKING:
    from nwexpress.infrastructure.cli import Cli
    from nwexpress.infrastructure.run_identity import RunIdentity


def run_request(cli: Cli, arguments, identity: RunIdentity) -> int:
    cli.admit_lane(identity, "request")
    cli._how.bind_run(identity.feature, lambda: identity.repo)

    directory = identity.state

    how = cli._how
    read = SectionReader(how, str(directory)).read(
        {
            "problem": arguments.problem,
            "deliver": arguments.deliver,
            "decisions": arguments.decisions,
            "acceptance": arguments.acceptance,
            "test_changes": arguments.test_changes,
        }
    )
    sections = RequestSections(
        title=arguments.title,
        problem=read["problem"],
        deliver=read["deliver"],
        decisions=read["decisions"],
        acceptance=read["acceptance"],
        test_changes=read["test_changes"],
        scratch=arguments.scratch
        if arguments.scratch is not None
        else str(directory.resolve() / SCRATCH_FOLDER),
    )
    files = RequestFiles()
    decision = identity.decision
    document = RequestFile(decision)
    text = RequestWriter(how).plan(
        card=arguments.card,
        sections=sections,
        template=files.read_template(),
        request_path=str(document.path),
        request_exists=document.exists(),
        force=arguments.force,
        domains_required=request_domains_required(Path.cwd(), Path.home()),
    )
    if identity.open_workspace().is_initialized():
        cli._initialized(identity)
    document.apply(text)
    sentences = len(RequestSentences.from_text(text).sentences)
    print(f"wrote {document.path} with {sentences} numbered sentences")
    print(
        f"RED evidence: the oracle step keeps its RED values in {identity.open_workspace().journal_path}; "
        "the raw report is removed when the step is recorded, so the committed record names the base and candidate commits"
    )
    return 0
