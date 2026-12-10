"""The shell of `nwexpress answer`: it records the answer through the recorder and prints the line it names."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.application.answer_recorder import AnswerRecorder


if TYPE_CHECKING:
    from nwexpress.infrastructure.cli import Cli
    from nwexpress.infrastructure.workspace import Workspace


def run_answer(cli: Cli, arguments, workspace: Workspace, workflow) -> int:
    answer = AnswerRecorder(workspace, workflow, cli._how).answer(
        arguments.author, arguments.text
    )
    print(f"answer recorded after '{answer.after_step}' by {answer.author}")
    return 0
