"""The effects that read an examination workspace from disk: its entries as observed, and its real path."""

import stat
from pathlib import Path

from nwcore.examine.workspace.workspace_entry import WorkspaceEntry


def enumerate_entries(workspace):
    entries = []

    def visit(directory):
        for path in sorted(directory.iterdir()):
            relative = path.relative_to(workspace).as_posix()
            mode = path.lstat().st_mode
            if stat.S_ISLNK(mode):
                entries.append(WorkspaceEntry(relative, "link"))
            elif stat.S_ISDIR(mode):
                entries.append(WorkspaceEntry(relative, "dir"))
                if relative != "scratch":
                    visit(path)
            elif stat.S_ISREG(mode):
                entries.append(
                    WorkspaceEntry(
                        relative,
                        "file",
                        path.read_bytes(),
                        bool(mode & 0o222),
                    )
                )
            else:
                entries.append(WorkspaceEntry(relative, "other"))

    visit(workspace)
    return tuple(entries)


def real_path(workspace):
    """The workspace named through the real path of its parent. A link above the workspace, such as the
    system folder on macOS (/var -> /private/var), is resolved; a link inside the workspace is still seen
    by the inspection, since only the parent is resolved."""
    absolute = Path(workspace).absolute()
    return absolute.parent.resolve() / absolute.name
