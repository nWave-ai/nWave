"""The value checks of the nwdes keys that nwdes owns. The common keys are checked by nwcore's key table.

A refusal's HOW is empty, which the reader fills with the default "Supply {key} with the declared configuration shape in
{source}." (the base wording); a HOW given here is a template that may use {key} and {source}.
"""

from nwcore.domain.configuration.checks.directories import (
    NOT_REPOSITORY_RELATIVE,
    NOT_TEXT,
    directory_reason,
)
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built


DEFAULT_HOW = ""


def directory_check(value: object):
    reason = directory_reason(value)
    if reason == NOT_TEXT:
        return refuse(
            "ConfigurationMalformed", "Expected a directory string.", DEFAULT_HOW
        )
    if reason == NOT_REPOSITORY_RELATIVE:
        return refuse(
            "DestinationInvalid",
            "Directory must be repository-relative, without traversal, line boundaries or edge whitespace.",
            "Set {key} in {source} to a repository-relative directory with no '..' segment.",
        )
    return Built(value)
