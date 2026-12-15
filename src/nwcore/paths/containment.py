"""Whether a path lies under a root, by the spelling of the host: Windows folds letter case and trailing dots, POSIX does not."""

from __future__ import annotations

from nwcore.paths.path_flavour import PathFlavour
from nwcore.paths.windows_name_key import windows_name_key


def contained(path, root, flavour):
    """Whether path is root or lies under it. The spelling of the host decides: on Windows both separators are
    separators and names are compared by _windows_key, which folds letter case one character for one character and
    drops the trailing run of dots and spaces from the LAST component only (Win32 names the final `name..` the folder
    `name`); an intermediate component keeps its spelling, since `name../x` is not the file `name/x`. On POSIX the paths are
    compared as written, exactly as they always were. Lexical: the adapters pass the
    resolved paths, so no short name is expanded here, and a spelling that does not place the path under the root is
    refused."""
    if flavour is PathFlavour.WINDOWS:
        path = _windows_key(path)
        root = _windows_key(root)
    return path == root or path.startswith(root.rstrip("/") + "/")


def _windows_key(spelling):
    """The key of a Windows path. The LAST component loses its whole trailing run of dots and spaces: Win32 names the
    final `a..`, `a. `, `a .` and `a  ` the folder `a` (runs 43998589385, 44001327589, 44005927430). An INTERMEDIATE
    component loses exactly one trailing dot and nothing else: `a./x` is the file `a/x`, while `a../x`, `a. /x`, `a  /x`,
    `a .../x` and `a ./x` are not (runs 44007562795, 44009206170). The case key applies to every component. Leading and
    inner dots and spaces are not changed; they were not observed to be."""
    *intermediate, final = spelling.replace("\\", "/").split("/")
    return "/".join(
        [windows_name_key(_without_one_trailing_dot(part)) for part in intermediate]
        + [windows_name_key(_without_trailing_dots_and_spaces(final))]
    )


def _without_one_trailing_dot(folder):
    """An intermediate component without exactly one trailing dot, when a name remains before it. `.` and `..` keep
    their meaning: a component with no name character before the dot keeps itself."""
    if folder.endswith(".") and folder[:-1].strip(". "):
        return folder[:-1]
    return folder


def _without_trailing_dots_and_spaces(folder):
    """A folder name without its trailing run of dots and spaces. A name that is only dots and spaces keeps itself,
    so the components `.` and `..` keep their meaning and an empty component stays empty."""
    stripped = folder.rstrip(". ")
    return stripped if stripped else folder
