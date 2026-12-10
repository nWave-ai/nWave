"""The declared-command document a candidate commits: its public commands and the executables they run."""

import json
import re

from nwcore.examine.workspace.declaration import Declaration
from nwcore.examine.workspace.declared_command import DeclaredCommand
from nwcore.examine.workspace.examine_wording import ExamineWording
from nwcore.examine.workspace.launch import Launch
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built
from nwcore.strict_json.strict_object import strict_object


_COMMAND_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
_DECLARATION_KEYS = frozenset({"commands", "build"})
_COMMAND_KEYS = frozenset({"name", "path"})


def _declaration_defect(why, wording: ExamineWording):
    return Defect(
        f"InputUnreadable: {wording.declaration_file} at HEAD",
        why,
        f"Commit {wording.declaration_file} as a JSON object: a commands list of objects, each with the name "
        "of a public command and the relative path of its built executable, and optionally build with "
        f"the text that builds them; then rebuild {wording.prompt}.",
    )


def declaration_unreadable(wording: ExamineWording):
    return Defect(
        f"InputUnreadable: {wording.declaration_file} at HEAD",
        f"HEAD commits {wording.declaration_file} as something other than a regular file: a directory or a submodule",
        f"Commit {wording.declaration_file} as a regular JSON file naming each public command and the relative "
        f"path of its built executable, then rebuild {wording.prompt}.",
    )


def _command_problem(entry, earlier, path_problem):
    """Why one command entry is not admitted, or None when its name and path are plain."""
    if not isinstance(entry, dict) or set(entry) != _COMMAND_KEYS:
        return "each command is an object with exactly the keys name and path"
    name, path = entry["name"], entry["path"]
    if not isinstance(name, str) or not _COMMAND_NAME.fullmatch(name):
        return (
            f"command name {name!r} is not a plain word: it starts with a letter or digit, "
            "then holds letters, digits, '-' or '_'"
        )
    if name in earlier:
        return f"command {name} is declared more than once"
    if not isinstance(path, str):
        return f"the path of command {name} is not a relative path inside the candidate"
    problem = path_problem(path)
    if problem is not None:
        return f"the path {path!r} of command {name} {problem}"
    return None


def _first_problem(entries, path_problem):
    names = ()
    for entry in entries:
        problem = _command_problem(entry, names, path_problem)
        if problem is not None:
            return problem
        names = (*names, entry["name"])
    return None


def neutral_declaration(text, wording: ExamineWording, path_problem):
    """The declaration HEAD commits in the declaration file, or its first defect."""
    try:
        raw = json.loads(text.decode("utf-8"), object_pairs_hook=strict_object)
    except (ValueError, UnicodeError) as error:
        return checked(
            None, (_declaration_defect(f"it is not valid JSON ({error})", wording),)
        )
    if not isinstance(raw, dict):
        return checked(None, (_declaration_defect("it is not a JSON object", wording),))
    unknown = sorted(set(raw) - _DECLARATION_KEYS)
    if unknown:
        return checked(
            None,
            (
                _declaration_defect(
                    f"it holds keys {wording.actor} does not read: "
                    + ", ".join(unknown),
                    wording,
                ),
            ),
        )
    entries = raw.get("commands")
    if not isinstance(entries, list) or not entries:
        return checked(
            None,
            (
                _declaration_defect(
                    "commands must be a non-empty list of command objects", wording
                ),
            ),
        )
    build = raw.get("build", "")
    if not isinstance(build, str):
        return checked(
            None,
            (
                _declaration_defect(
                    "build must be the text that builds the executables", wording
                ),
            ),
        )
    problem = _first_problem(entries, path_problem)
    if problem is not None:
        return checked(None, (_declaration_defect(problem, wording),))
    return Built(
        Declaration(
            Launch.DECLARED_EXECUTABLE,
            tuple(DeclaredCommand(entry["name"], entry["path"]) for entry in entries),
            None,
            tuple(entry["path"] for entry in entries),
            build,
        )
    )
