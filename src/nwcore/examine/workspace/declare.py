"""One declaration from what a candidate commits: the explicit declaration decides, and two that disagree are refused."""

from nwcore.examine.workspace.declared_commands import neutral_declaration
from nwcore.examine.workspace.examine_wording import ExamineWording
from nwcore.examine.workspace.python_manifest import python_declaration
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Refused


def _no_declaration(wording: ExamineWording):
    return Defect(
        wording.no_declaration_title,
        wording.no_declaration_why,
        f"Commit {wording.declaration_file} naming each public command and the relative path of its built "
        f"executable, then rebuild {wording.prompt}.",
    )


def _listed(declared):
    return ", ".join(sorted(command.name for command in declared.value.commands))


def _contradiction(console, neutral, wording: ExamineWording):
    python, declaration = wording.python_manifest, wording.declaration_file
    return Defect(
        f"InputUnreadable: {python} and {declaration} at HEAD",
        f"{python} declares the console commands {_listed(console)}, and "
        f"{declaration} declares {_listed(neutral)}: the two name different public "
        f"commands, so {wording.actor} cannot tell which commands are public",
        f"Make {python} and {declaration} name the same public commands, or remove "
        f"the [project.scripts] table from {python} so {declaration} decides, then "
        f"rebuild {wording.prompt}.",
    )


def declare(manifests, wording: ExamineWording, path_problem):
    """One declaration from what HEAD commits. The explicit declaration decides; the Python manifest decides
    alone only when it declares no console script, and two declarations that name different commands are refused
    naming both files."""
    python = manifests.get(wording.python_manifest)
    explicit = manifests.get(wording.declaration_file)
    console = None if python is None else python_declaration(python, wording)
    if isinstance(console, Refused):
        return console
    if explicit is None:
        return (
            console
            if console is not None
            else checked(None, (_no_declaration(wording),))
        )
    neutral = neutral_declaration(explicit, wording, path_problem)
    if (
        isinstance(neutral, Refused)
        or console is None
        or not console.value.commands
        or not neutral.value.commands
    ):
        return neutral
    if {command.name for command in console.value.commands} == {
        command.name for command in neutral.value.commands
    }:
        return neutral
    return checked(None, (_contradiction(console, neutral, wording),))
