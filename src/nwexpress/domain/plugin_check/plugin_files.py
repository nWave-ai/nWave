"""The files of a plugin whose names passed the name rule: the only value an install or a load accepts.

The manifest is plugin.toml; a rows file ends with -rows.toml; every other TOML file is a flow, named by its stem. This value keeps
the names of the files only: no other part of a file takes part in the plugin's identity. Only the check builds this value, and
the constructor refuses a name the file-name rule refuses, as a second line of defence. The suffixes are defined here once; the
rows reader of the application layer reads the same suffix through is_rows_name.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwexpress.domain.plugin_check.plugin_file_name import file_name_defect
from nwexpress.domain.plugin_check.shown_name import shown_name


MANIFEST = "plugin.toml"
TOML_SUFFIX = ".toml"
ROWS_SUFFIX = "-rows.toml"


def is_toml_name(name: str) -> bool:
    return name.endswith(TOML_SUFFIX)


def is_rows_name(name: str) -> bool:
    return "/" not in name and name.endswith(ROWS_SUFFIX)


def is_flow_name(name: str) -> bool:
    return (
        "/" not in name
        and is_toml_name(name)
        and name != MANIFEST
        and not is_rows_name(name)
    )


def is_skill_path(name: str) -> bool:
    """True for the one nested shape a plugin may hold: skills/NAME/FILE."""
    parts = name.split("/")
    return len(parts) == 3 and parts[0] == "skills"


@dataclass(frozen=True)
class PluginFiles:
    names: tuple[str, ...]

    def __post_init__(self) -> None:
        for name in self.names:
            if file_name_defect(name) is not None or (
                "/" in name and not is_skill_path(name)
            ):
                raise ValueError(f"not a plugin file name: '{shown_name(name)}'")

    def flow_names(self) -> tuple[str, ...]:
        return tuple(
            sorted(
                name[: -len(TOML_SUFFIX)] for name in self.names if is_flow_name(name)
            )
        )
