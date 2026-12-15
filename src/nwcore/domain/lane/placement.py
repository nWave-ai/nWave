"""Where a lane's worktree and its uv environment are placed: one rule for every tool.

The lanes root is a configured path relative to the repository root (default lanes). The lane name is one folder name.
Both are refused before any path is joined when they could leave the lanes root: a root that is absolute or has a dot
segment, a name that is empty, a dot name, hidden, or contains a separator or a control character. The uv environment of
a lane is one folder under the git common directory, outside every worktree, so no lane carries a build directory of its
own (the commit hook dispatcher, scripts/hooks/in_place_hooks.py, is stdlib-only and mirrors the lane-environments row).
Values only: no file is read and no path is resolved here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.arguments.argument_refused import ArgumentRefused
from nwcore.domain.arguments.checks import exact_text, refused_by_value
from nwcore.domain.arguments.path_check import exact_path
from nwcore.domain.location.common_locations import COMMON_LOCATIONS


if TYPE_CHECKING:
    from pathlib import Path


DEFAULT_LANES_ROOT = "lanes"


class LanePlacementRefused(ArgumentRefused, Exception):
    """The refusal of a lanes root or a lane name: WHAT is wrong, WHY it is refused, HOW to correct it. It is an
    ArgumentRefused, so it names the function, parameter, rejected type and expected kind of the position it refuses, and
    an Exception, so existing callers that catch it keep catching it."""

    def __init__(self, what: str, why: str, how: str) -> None:
        Exception.__init__(self, what)
        object.__setattr__(self, "function", "lane placement")
        object.__setattr__(self, "parameter", "lanes root or lane name")
        object.__setattr__(self, "rejected", "str")
        object.__setattr__(self, "expected", "a lane placement text")
        object.__setattr__(self, "what", what)
        object.__setattr__(self, "why", why)
        object.__setattr__(self, "how", how)

    def __str__(self) -> str:
        return f"WHAT: {self.what}\nWHY: {self.why}\nHOW: {self.how}"


def _control(text: str) -> bool:
    return any(ord(character) < 32 or ord(character) == 127 for character in text)


def _name_refusal(name: str) -> LanePlacementRefused | None:
    """The refusal of a lane name that is not one plain folder name, or None when the name is usable."""
    if name == "":
        return LanePlacementRefused(
            "the lane name is empty",
            "a lane needs a folder name of its own",
            "give a lane name such as lane-unify",
        )
    if name in (".", "..") or name.startswith("."):
        return LanePlacementRefused(
            f"the lane name {name!r} is a dot name",
            "a dot name is the current folder, its parent, or a hidden folder that lane commands do not list",
            "give a visible lane name such as lane-unify",
        )
    if "/" in name or "\\" in name:
        return LanePlacementRefused(
            f"the lane name {name!r} contains a path separator",
            "a lane is one folder directly under the lanes root, so its name cannot contain a separator",
            "give a name without / or \\, such as lane-unify",
        )
    if _control(name):
        return LanePlacementRefused(
            f"the lane name {name!r} contains a control character",
            "a folder name with a control character cannot be typed, listed, or removed reliably",
            "give a name of printable characters, such as lane-unify",
        )
    return None


@refused_by_value
def lanes_root_parts(root: str) -> tuple[str, ...]:
    """The segments of a lanes root, or the refusal: a text of relative folder names that stay under the repository."""
    text = exact_text(root, "lanes_root_parts", "root")
    if text.startswith(("/", "\\")) or ":" in text.split("/", 1)[0] or _control(text):
        raise LanePlacementRefused(
            f"lanes.root {text!r} is not a relative folder path",
            "a lane placed outside the repository would be removed with a folder the project does not own",
            "declare lanes.root as a path relative to the repository root, such as lanes",
        )
    parts = tuple(part for part in text.replace("\\", "/").split("/") if part)
    if not parts or any(part in (".", "..") for part in parts):
        raise LanePlacementRefused(
            f"lanes.root {text!r} names no folder under the repository",
            "a lane placed at the repository root or above it would leave the lanes folder",
            "declare lanes.root as a folder below the repository root, such as lanes",
        )
    return parts


@refused_by_value
def lane_placement(root: str, name: str) -> str:
    """The lane's folder as a path relative to the repository root: <root>/<name>. Refuses a root or a name that could
    leave the lanes root; the caller joins the result to the repository root it reads."""
    parts = lanes_root_parts(root)
    if isinstance(parts, ArgumentRefused):
        return parts
    text = exact_text(name, "lane_placement", "name")
    refusal = _name_refusal(text)
    if refusal is not None:
        raise refusal
    return "/".join((*parts, text))


@refused_by_value
def lane_environment_folder(common_directory: Path, lane: str) -> Path:
    """The uv environment folder of the lane named lane, under the git common directory of its repository."""
    folder = exact_path(common_directory, "lane_environment_folder", "common_directory")
    text = exact_text(lane, "lane_environment_folder", "lane")
    refusal = _name_refusal(text)
    if refusal is not None:
        raise refusal
    return folder.joinpath(*COMMON_LOCATIONS.segments("lane.environments"), text)
