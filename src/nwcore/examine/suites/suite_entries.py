"""The suite entries of a declaration: the first problem one holds, and the suites it declares when it holds none."""

import re

from nwcore.examine.declared_name import DECLARED_NAME
from nwcore.examine.suites.declared_suite import DeclaredSuite
from nwcore.examine.suites.timeout import Timeout


_VARIABLE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_KEYS = frozenset({"name", "argv", "forward", "approval", "timeout"})
_REQUIRED = frozenset({"name", "argv"})


def _argv_problem(name, argv, path_problem):
    if not isinstance(argv, list) or not argv:
        return f"the argv of suite {name} is not a non-empty list of words"
    if not all(isinstance(word, str) for word in argv):
        return f"the argv of suite {name} holds a word that is not text"
    if "\u0000" in "".join(argv):
        return f"the argv of suite {name} holds a NUL character"
    program = argv[0]
    if not program:
        return f"the argv of suite {name} starts with an empty word: it must name the program to start"
    if "/" in program or "\\" in program:
        problem = path_problem(program)
        if problem is not None:
            return (
                f"the argv of suite {name} starts with the path {program!r}, which {problem}: "
                "name a program on PATH, or a file by its path relative to the repository root"
            )
    return None


def _forward_problem(name, forward):
    if not isinstance(forward, list):
        return f"forward of suite {name} is not a list of variable names"
    seen = ()
    for variable in forward:
        if not isinstance(variable, str) or not _VARIABLE.fullmatch(variable):
            return (
                f"forward of suite {name} holds {variable!r}, which is not a variable name: it starts with a "
                "letter or '_', then holds letters, digits or '_' (names only, never a value)"
            )
        if variable in seen:
            return f"forward of suite {name} names the variable {variable} twice"
        seen = (*seen, variable)
    return None


def _field_problem(name, entry, path_problem):
    problem = _argv_problem(name, entry["argv"], path_problem)
    if problem is None and "forward" in entry:
        problem = _forward_problem(name, entry["forward"])
    approval = entry.get("approval")
    if (
        problem is None
        and "approval" in entry
        and (not isinstance(approval, str) or not approval.strip())
    ):
        problem = f"the approval of suite {name} is not a non-empty text saying why a person must approve it"
    if problem is None and "timeout" in entry:
        timeout = Timeout.problem(entry["timeout"])
        if timeout is not None:
            problem = f"suite {name}: {timeout}"
    return problem


def _entry_problem(entry, taken, path_problem):
    """Why one suite entry is not admitted, or None when it is plain."""
    shape = "each suite is an object with the keys name and argv, and optionally forward, approval and timeout"
    if not isinstance(entry, dict):
        return shape
    unknown = sorted(set(entry) - _KEYS)
    if unknown:
        return (
            f"{shape}; this suite holds keys the examiner does not read: "
            + ", ".join(unknown)
        )
    if not set(entry) >= _REQUIRED:
        return f"{shape}; this suite lacks " + ", ".join(sorted(_REQUIRED - set(entry)))
    name = entry["name"]
    if not isinstance(name, str) or not DECLARED_NAME.fullmatch(name):
        return (
            f"suite name {name!r} is not a plain word: it starts with a letter or digit, "
            "then holds letters, digits, '-' or '_'"
        )
    if name in taken:
        return f"{name} is declared twice among the commands and suites: each name is used once"
    return _field_problem(name, entry, path_problem)


def first_problem(entries, command_names, path_problem):
    """The first problem any suite entry holds, or None. ``command_names`` are the names the commands already use."""
    if not isinstance(entries, list):
        return "suites must be a list of suite objects"
    taken = tuple(command_names)
    for entry in entries:
        problem = _entry_problem(entry, taken, path_problem)
        if problem is not None:
            return problem
        taken = (*taken, entry["name"])
    return None


def declared_suites(entries):
    """The suites of entries that hold no problem."""
    return tuple(
        DeclaredSuite(
            entry["name"],
            tuple(entry["argv"]),
            tuple(entry.get("forward", ())),
            entry.get("approval"),
            Timeout.declared(entry.get("timeout"), Timeout.SUITE_DEFAULT),
        )
        for entry in entries
    )
