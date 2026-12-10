"""Whether a read may return a path: only a path under the public projection, with no symlink component."""

import posixpath

from nwcore.examine.workspace.layout import PUBLIC_DIRECTORY
from nwcore.examine.workspace.read_plan import ReadPlan
from nwcore.examine.workspace.workspace_rules import WorkspaceRules
from nwcore.paths.containment import contained
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built


def prepare_read(workspace, path, resolved, symlink, rules: WorkspaceRules):
    public = workspace.path + "/" + PUBLIC_DIRECTORY
    if (
        posixpath.isabs(path)
        or not contained(resolved, public, rules.flavour)
        or symlink
    ):
        return checked(
            None,
            (
                Defect(
                    f"{rules.wording.read_refusal}: " + path,
                    rules.wording.read_admission,
                    rules.wording.read_refused_how,
                ),
            ),
        )
    return Built(ReadPlan(resolved))
