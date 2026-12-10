"""The refusal for a declared executable that cannot be run from the checkout, named by its cause."""

import posixpath
import shlex

from nwcore.examine.workspace.examine_wording import ExamineWording
from nwcore.examine.workspace.rebuild import rebuild
from nwcore.paths.windows_declared_status import (
    NOT_DIRECTORY,
    REPARSE_POINT,
    WINDOWS_NOT_PROGRAM,
)
from nwcore.result.defect import Defect


def _missing_executable(path, build, wording: ExamineWording):
    return Defect(
        "InputUnreadable: " + path,
        "the declared command runs the executable at this path, and no regular executable file is there",
        f"Remove anything at {path} that is not a regular file, then {rebuild(build)} so that {path} "
        f"is a regular executable file, then rebuild {wording.prompt}.",
    )


def _windows_not_program(path, build, wording: ExamineWording):
    renamed = posixpath.splitext(path)[0] + ".exe"
    return Defect(
        "InputUnreadable: " + path,
        "the declared name is a regular file that does not end in .exe; on Windows the file-name suffix decides what can be run",
        f'rename {path} to {renamed} (or build {renamed}), set the "path" field of the command whose path is "{path}" '
        f'in {wording.declaration_file} to "{renamed}", commit {wording.declaration_file}, then rebuild {wording.prompt}.',
    )


def _not_executable(path, build, wording: ExamineWording):
    return Defect(
        "InputUnreadable: " + path,
        "the declared command runs the file at this path, and that file has no execute permission",
        f"Run chmod +x -- {shlex.quote(path)} in the candidate checkout, then rebuild {wording.prompt}.",
    )


def _symlink_executable(path, build, wording: ExamineWording):
    return Defect(
        "InputUnreadable: " + path,
        f"the declared path ends in a symlink, so {wording.actor} would run a file other than the built "
        "executable at this path",
        f"Remove the symlink at {path} and {rebuild(build)} so that {path} is the built executable "
        f"as a regular file, then rebuild {wording.prompt}.",
    )


def _symlink_directory_executable(path, build, wording: ExamineWording):
    return Defect(
        "InputUnreadable: " + path,
        "a directory on the declared path is a symlink, so the built executable would be written "
        "and run through a link",
        f"Remove the symlinked directory on the path to {path} (the symlink, not a real directory) "
        f"and {rebuild(build)}, which creates real directories and the built executable at {path}, "
        f"then rebuild {wording.prompt}.",
    )


def _not_directory_executable(path, build, wording: ExamineWording):
    return Defect(
        "InputUnreadable: " + path,
        "a component of the declared path is not a directory: it is a regular file where a directory is needed",
        f"Remove the file where a directory is needed on the path to {path} and {rebuild(build)}, which "
        f"creates the directories and the built executable at {path}, then rebuild {wording.prompt}.",
    )


def _no_access_executable(path, build, wording: ExamineWording):
    return Defect(
        "InputUnreadable: " + path,
        "the declared path cannot be opened by this user: a directory on it cannot be searched by "
        "this user",
        f"Give the user who runs {wording.prompt} search permission on every directory on the "
        f"path to {path}, then rebuild {wording.prompt}.",
    )


def _unreadable_executable(path, build, wording: ExamineWording):
    return Defect(
        "InputUnreadable: " + path,
        f"the system cannot open the declared path for a reason {wording.actor} does not name",
        f"Shorten the declared file name if the file system refuses its length; otherwise fix the "
        f"file-system error on the path to {path}; then {rebuild(build)} so that {path} is the built "
        f"executable, then rebuild {wording.prompt}.",
    )


def _no_descriptor_walk(path, build, wording: ExamineWording):
    return Defect(
        "InputUnreadable: " + path,
        "this platform cannot open each name of the declared path without following a symbolic link, "
        f"so {wording.actor} cannot pin the file it would run",
        wording.no_descriptor_walk_how,
    )


def _reparse_point_executable(path, build, wording: ExamineWording):
    return Defect(
        "InputUnreadable: " + path,
        "a name on the declared path is a symbolic link, junction or mount point, so "
        f"{wording.actor} cannot tell which file it would run",
        f"Remove the link or junction on the path to {path} and make the declared file a regular file in its place, "
        f"then {rebuild(build)}, so that {path} is the built executable, then rebuild {wording.prompt}.",
    )


def _not_readable(path, build, wording: ExamineWording):
    return Defect(
        "InputUnreadable: " + path,
        "this platform has no O_PATH, so "
        f"{wording.actor} opens each directory and the file on the declared "
        "path for reading, and this user cannot read one of them",
        f"Give the user who runs {wording.prompt} read permission on the file at {path} and read and "
        "search permission on every directory on the path (chmod u+rx on each directory, chmod u+r on "
        f"the file), then rebuild {wording.prompt}.",
    )


_EXECUTABLE_REFUSALS = {
    "not_executable": _not_executable,
    "symlink": _symlink_executable,
    "symlink_directory": _symlink_directory_executable,
    NOT_DIRECTORY: _not_directory_executable,
    "no_access": _no_access_executable,
    "not_readable": _not_readable,
    "no_descriptor_walk": _no_descriptor_walk,
    REPARSE_POINT: _reparse_point_executable,
    WINDOWS_NOT_PROGRAM: _windows_not_program,
    "unreadable": _unreadable_executable,
}


def executable_defect(path, status, build, wording: ExamineWording):
    """The refusal for a declared executable that cannot be run from the checkout, named by its cause."""
    refuse = _EXECUTABLE_REFUSALS.get(status, _missing_executable)
    return refuse(path, build, wording)
