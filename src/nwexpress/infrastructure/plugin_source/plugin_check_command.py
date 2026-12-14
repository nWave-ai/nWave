"""The plugin check command: reads a plugin folder and checks it whole, printing every defect or one ok line.

A folder that passes prints one line naming the plugin and its version as ok, and exits 0. A folder that is refused prints every
defect on stderr, each as one WHAT, WHY and HOW line, and exits 1. A path that is not a folder is refused on its own line.
"""

from __future__ import annotations

import sys
from pathlib import Path

from nwexpress.domain.plugin_check.check_plugin_files import check_plugin_files
from nwexpress.domain.plugin_check.shown_name import shown_name
from nwexpress.domain.refused_manifest import RefusedManifest
from nwexpress.infrastructure.plugin_source.defect_line import defect_line
from nwexpress.infrastructure.plugin_source.plugin_folder_reader import (
    PluginFolderReader,
)


def run_plugin_check(folder: str) -> int:
    path = Path(folder)
    if not path.is_dir():
        print(
            f"WHAT: no plugin folder at '{folder}'. WHY: a plugin is checked as one folder, and nothing else is read. "
            "HOW: nwave-ai plugin check <folder>, with the folder that holds the plugin's plugin.toml.",
            file=sys.stderr,
        )
        return 1
    checked = check_plugin_files(PluginFolderReader.read(path))
    if isinstance(checked, RefusedManifest):
        for defect in checked.defects:
            print(defect_line(defect), file=sys.stderr)
        return 1
    print(
        f"{shown_name(checked.manifest.name.value)} {shown_name(checked.manifest.version.value)} ok",
    )
    return 0
