"""The shell of `nwexpress request`: it reads the four sections, asks the request writer for the document text, and writes it.

The request writes only into the workspace and runs before init: like init, it is admitted by the delivery-root guard, not by the
resolver, so its example line names the repository the call named.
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
    cli._how.bind_run(identity.feature, lambda: identity.repo)

    directory = identity.state

    how = cli._how
    read = SectionReader(how, str(directory)).read(
        {
            "problem": arguments.problem,
            "deliver": arguments.deliver,
            "decisions": arguments.decisions,
            "acceptance": arguments.acceptance,
        }
    )
    sections = RequestSections(
        title=arguments.title,
        problem=read["problem"],
        deliver=read["deliver"],
        decisions=read["decisions"],
        acceptance=read["acceptance"],
        scratch=arguments.scratch
        if arguments.scratch is not None
        else str(directory.resolve() / SCRATCH_FOLDER),
    )
    files = RequestFiles()
    decision = identity.decision_under(Path.cwd())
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
    document.apply(text)
    sentences = len(RequestSentences.from_text(text).sentences)
    print(f"wrote {document.path} with {sentences} numbered sentences")
    print(
        f"RED evidence: the oracle step keeps its RED values in {identity.open_workspace().journal_path}; "
        "the raw report is removed when the step is recorded, so the committed record names the base and candidate commits"
    )
    return 0
