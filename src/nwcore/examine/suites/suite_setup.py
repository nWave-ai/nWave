"""The setup check of an examination: every suite's program was looked for, never started, and each one not found is a host setup error."""

from nwcore.examine.suites.program_lookup import ProgramLookup
from nwcore.examine.suites.suite_refusals import program_not_started
from nwcore.examine.workspace.examine_wording import ExamineWording
from nwcore.result.checks import checked


def suite_setup_defects(
    suites, lookups: tuple[ProgramLookup, ...], wording: ExamineWording
):
    """Built(None) when every suite's program can be started, else one defect for each that cannot; ``lookups``
    holds the lookup of each suite's first word, in the order of ``suites``."""
    return checked(
        None,
        tuple(
            program_not_started(suite, lookup, wording)
            for suite, lookup in zip(suites, lookups, strict=True)
            if not lookup.starts
        ),
    )
