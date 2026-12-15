"""The refusal for a workspace that is not a fresh projection of the committed public files."""

from nwcore.examine.workspace.examine_wording import ExamineWording
from nwcore.result.defect import Defect


def workspace_contaminated(entries, wording: ExamineWording):
    return Defect(
        "WorkspaceContaminated: " + ", ".join(entries),
        "The workspace differs from the committed public projection and scratch, "
        "contains a symlink or checkout path, or is inside a checkout.",
        wording.contaminated_how,
    )
