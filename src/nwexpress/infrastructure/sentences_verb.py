"""The shell of `nwexpress sentences`: it names the request to number, binds the run when run options are given, and prints.

--request FILE numbers that file. --feature and --repo-root name the run: the run is bound, so every refusal prints a command that runs
for it, and, without --request, its REQUEST.md is the file numbered. The decision of each refusal is in application/sentences_command.py.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.application.sentences_command import (
    missing_request_refusal,
    request_not_written_refusal,
)
from nwexpress.infrastructure.request_files import RequestFile
from nwexpress.infrastructure.request_sentences_reader import read_request_sentences


if TYPE_CHECKING:
    from nwexpress.infrastructure.cli import Cli


def run_sentences(cli: Cli, arguments) -> int:
    run_given = arguments.feature is not None or arguments.repo_root is not None
    if arguments.request is None and not run_given:
        raise missing_request_refusal(cli._how)
    identity = (
        cli._bind_run(arguments.feature, arguments.repo_root) if run_given else None
    )
    if arguments.request is not None:
        file = arguments.request
    else:
        document = RequestFile(identity.decision).path
        if not document.is_file():
            raise request_not_written_refusal(str(document), cli._how)
        file = str(document)
    for line in read_request_sentences(file, cli._how).to_values():
        print(line)
    return 0
