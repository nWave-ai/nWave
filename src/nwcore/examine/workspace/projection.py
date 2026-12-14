"""The public projection of a candidate: refused when it holds no public file, when the candidate is in its own workspace or a declared executable is not runnable."""

from nwcore.examine.workspace.contamination import workspace_contaminated
from nwcore.examine.workspace.examine_wording import ExamineWording
from nwcore.examine.workspace.executable_refusals import executable_defect
from nwcore.examine.workspace.public_projection import PublicProjection
from nwcore.examine.workspace.public_set_refusals import empty_public_set
from nwcore.paths.windows_declared_status import MISSING, OK
from nwcore.result.checks import checked
from nwcore.result.outcome import Built, Refused


def required_paths(declared):
    return declared.value.required if isinstance(declared, Built) else ()


def public_projection(files, declared, candidate, executables, wording: ExamineWording):
    """files are the public (name, content) pairs; executables maps each required path to its status."""
    tainted = tuple(name for name, content in files if candidate.encode() in content)
    if tainted:
        return checked(None, (workspace_contaminated(tainted, wording),))
    empty = () if files else (empty_public_set(wording),)
    if isinstance(declared, Refused):
        return checked(None, (*declared.defects, *empty))
    value = declared.value
    problems = tuple(
        executable_defect(path, executables.get(path, MISSING), value.build, wording)
        for path in value.required
        if executables.get(path, MISSING) != OK
    )
    if problems or empty:
        return checked(None, (*problems, *empty))
    return Built(
        PublicProjection(
            tuple(files),
            value.launch,
            value.commands,
            value.package_parents,
            value.build,
            value.suites,
        )
    )
