"""The git reads a public projection takes from the candidate's committed files at HEAD."""

import os

from nwcore.git.environment import without_git_variables
from nwcore.git.failure import failure_text
from nwcore.git.git_run import GitNotRun
from nwcore.git.invoke import invoke
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built


def git_for_projection(root, arguments):
    result = invoke(
        str(root),
        arguments,
        environment=without_git_variables(os.environ),
    )
    if isinstance(result, GitNotRun) or result.code != 0:
        return checked(
            None,
            (
                Defect(
                    "InputUnreadable: git " + " ".join(arguments),
                    failure_text(result),
                    "Run the examine prompt from a git checkout of the candidate with git on PATH; "
                    "the public projection reads committed files at HEAD.",
                ),
            ),
        )
    return Built(result.stdout)
