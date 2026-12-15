"""The declared-command document a candidate commits: its public commands and the executables they run, and its suites."""

import json

from nwcore.examine.declared_name import DECLARED_NAME
from nwcore.examine.suites.suite_entries import declared_suites, first_problem
from nwcore.examine.suites.timeout import Timeout
from nwcore.examine.workspace.declaration import Declaration
from nwcore.examine.workspace.declared_command import DeclaredCommand
from nwcore.examine.workspace.examine_wording import ExamineWording
from nwcore.examine.workspace.launch import Launch
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built
from nwcore.strict_json.strict_object import strict_object


_DECLARATION_KEYS = frozenset({"commands", "build", "suites"})
_COMMAND_KEYS = frozenset({"name", "path", "timeout"})
_COMMAND_REQUIRED = frozenset({"name", "path"})


def _declaration_defect(why, wording: ExamineWording):
    return Defect(
        f"InputUnreadable: {wording.declaration_file} at HEAD",
        why,
        f"Commit {wording.declaration_file} as a JSON object: a commands list of objects, each with the name "
        "of a public command and the relative path of its built executable (and optionally a timeout in "
        "seconds); and optionally a suites list of objects, each with the name and the argv of one of the "
        "project's own commands (and optionally forward, approval and timeout); and optionally build with "
        f"the text that builds them; then rebuild {wording.prompt}. An empty commands list says that the "
        "project has nothing runnable.",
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
    if (
        not isinstance(entry, dict)
        or not set(entry) >= _COMMAND_REQUIRED
        or not set(entry) <= _COMMAND_KEYS
    ):
        return "each command is an object with the keys name and path, and optionally timeout"
    name, path = entry["name"], entry["path"]
    if not isinstance(name, str) or not DECLARED_NAME.fullmatch(name):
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
    if "timeout" in entry:
        problem = Timeout.problem(entry["timeout"])
        if problem is not None:
            return f"command {name}: {problem}"
    return None


def _first_problem(entries, path_problem):
    names = ()
    for entry in entries:
        problem = _command_problem(entry, names, path_problem)
        if problem is not None:
            return problem
        names = (*names, entry["name"])
    return None


def _refused(why, wording: ExamineWording):
    return checked(None, (_declaration_defect(why, wording),))


def _commands_problem(raw, path_problem):
    """The first problem of the commands of a declaration, or None when it declares none or only plain ones."""
    entries = raw.get("commands", [])
    if not isinstance(entries, list):
        return "commands must be a list of command objects"
    return _first_problem(entries, path_problem)


def _suites_problem(raw, path_problem):
    """The first problem of the suites of a declaration, or None when it declares none or only plain ones."""
    if "suites" not in raw:
        return None
    names = tuple(
        entry["name"]
        for entry in raw.get("commands", [])
        if isinstance(entry, dict) and isinstance(entry.get("name"), str)
    )
    return first_problem(raw["suites"], names, path_problem)


def _declared_command(entry):
    return DeclaredCommand(
        entry["name"],
        entry["path"],
        Timeout.declared(entry.get("timeout"), Timeout.COMMAND_DEFAULT),
    )


def neutral_declaration(text, wording: ExamineWording, path_problem):
    """The declaration HEAD commits in the declaration file, or its first defect."""
    try:
        raw = json.loads(text.decode("utf-8"), object_pairs_hook=strict_object)
    except (ValueError, UnicodeError) as error:
        return _refused(f"it is not valid JSON ({error})", wording)
    if not isinstance(raw, dict):
        return _refused("it is not a JSON object", wording)
    unknown = sorted(set(raw) - _DECLARATION_KEYS)
    if unknown:
        return _refused(
            f"it holds keys {wording.actor} does not read: " + ", ".join(unknown),
            wording,
        )
    if "commands" not in raw and "suites" not in raw:
        return _refused(
            "it declares neither commands nor suites: name the public commands, the suites, or an empty "
            "commands list when the project has nothing runnable",
            wording,
        )
    build = raw.get("build", "")
    if not isinstance(build, str):
        return _refused("build must be the text that builds the executables", wording)
    problem = _commands_problem(raw, path_problem) or _suites_problem(raw, path_problem)
    if problem is not None:
        return _refused(problem, wording)
    entries = raw.get("commands", [])
    return Built(
        Declaration(
            Launch.DECLARED_EXECUTABLE,
            tuple(_declared_command(entry) for entry in entries),
            None,
            tuple(entry["path"] for entry in entries),
            build,
            declared_suites(raw.get("suites", [])),
        )
    )
