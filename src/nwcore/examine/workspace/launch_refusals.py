"""The refusals for a declared executable the system will not start, or that changed before its start."""

import errno

from nwcore.examine.workspace.examine_wording import ExamineWording
from nwcore.examine.workspace.rebuild import rebuild
from nwcore.result.defect import Defect


def executable_launch_failure(path, error, build, wording: ExamineWording):
    """The refusal for a declared executable the system will not start, named by the error's cause.

    error is the OSError of the launch: EACCES or EPERM is a file system that refuses execution (noexec),
    ENOEXEC is a file that is not a program, and any other error has no remedy that can be named.
    """
    reason = error.strerror or str(error)
    if error.errno in (errno.EACCES, errno.EPERM):
        return Defect(
            "InputUnreadable: " + path,
            f"the system refuses to run the file ({reason}); the file system holding the checkout "
            "may be mounted noexec, and rebuilding in the same checkout cannot change that",
            "Copy the candidate checkout with cp -a CHECKOUT NEW_LOCATION to a filesystem mounted "
            f"with exec, {rebuild(build, 'the copy')}, {wording.copy_then_examine}",
        )
    if error.errno == errno.ENOEXEC:
        return Defect(
            "InputUnreadable: " + path,
            f"the file at {path} is not a program the system can run ({reason})",
            f"Remove the file at {path}, then {rebuild(build)} so that {path} is the built executable, "
            f"then rebuild {wording.prompt}.",
        )
    return Defect(
        "InputUnreadable: " + path,
        f"the system cannot start the file at {path} ({reason})",
        f"nothing to run: {wording.actor} names no command for this error; check the file system "
        f"holding the checkout, then rebuild {wording.prompt}.",
    )


def executable_changed(path, build, wording: ExamineWording):
    """The refusal for a declared file that is no longer the file verified before its descriptor start."""
    return Defect(
        "InputUnreadable: " + path,
        "the declared file changed after its descriptor launch was refused: it is no longer the "
        "file that was verified, so it is not started",
        f"Do not replace {path} {wording.during_run}; {rebuild(build)}, then rebuild {wording.prompt}.",
    )
