"""The lane layout template: where a feature's lane folder lies, relative to the main checkout.

The template holds the placeholders {feature} (exactly once) and {epic} (at most once). Every
syntax defect of a template is reported together; the ignore status of its root is a fact that the
shell checks against git before a lane is opened.
"""

import re
from dataclasses import dataclass

from nwcore.domain.arguments.argument_refused import ArgumentRefused
from nwcore.domain.configuration.common_keys import LANES_ROOT
from nwcore.domain.lane.placement import lanes_root_parts
from nwcore.paths.local_path import local_path
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwwork.configuration.keys import LANES_LAYOUT
from nwwork.domain.epic_id import EpicId
from nwwork.domain.feature_id import FeatureId
from nwwork.domain.refusal_of import refusal_of


_PLACEHOLDER = re.compile(r"\{([^{}]*)\}")
_KNOWN = ("epic", "feature")
KEY = LANES_LAYOUT
LANE_TAIL = "{epic}/{feature}"


def layout_defects(template: str) -> tuple[Defect, ...]:
    defects: list[Defect] = []
    if not local_path(template):
        defects.append(
            Defect(
                f"InvalidLayout: {KEY} = {template!r} is not a repository-relative path",
                "The lane folder must lie inside the repository: no '..' segment, no absolute "
                "start, no backslash, no empty or dot segment, no line break, no space at an edge.",
                f"Set {KEY} to a relative path such as lanes/{{epic}}/{{feature}}.",
            )
        )
    names = _PLACEHOLDER.findall(template)
    unknown = sorted({name for name in names if name not in _KNOWN})
    if unknown:
        defects.append(
            Defect(
                f"UnknownPlaceholder: {KEY} = {template!r} uses {unknown}",
                "Only {feature} and {epic} are substituted when a lane path is built.",
                f"Remove the unknown placeholder from {KEY}, or use {{feature}} and {{epic}}.",
            )
        )
    if re.search(r"[{}]", _PLACEHOLDER.sub("", template)):
        defects.append(
            Defect(
                f"UnbalancedBrace: {KEY} = {template!r}",
                "A brace opens or closes a placeholder and must pair with another.",
                f"Close every brace in {KEY}, for example lanes/{{epic}}/{{feature}}.",
            )
        )
    feature_count = names.count("feature")
    if feature_count != 1:
        defects.append(
            Defect(
                f"FeaturePlaceholder: {KEY} = {template!r} holds {{feature}} {feature_count} times",
                "The lane folder is named by the feature, so {feature} must appear exactly once.",
                f"Put {{feature}} exactly once in {KEY}, as its last segment.",
            )
        )
    epic_count = names.count("epic")
    if epic_count > 1:
        defects.append(
            Defect(
                f"EpicPlaceholder: {KEY} = {template!r} holds {{epic}} {epic_count} times",
                "The epic names one folder of the lane path, so {epic} may appear at most once.",
                f"Put {{epic}} at most once in {KEY}.",
            )
        )
    return tuple(defects)


@dataclass(frozen=True)
class Layout:
    template: str

    def __post_init__(self) -> None:
        if layout_defects(self.template):
            raise ValueError(f"not a lane layout: {self.template!r}")

    @property
    def root(self) -> str:
        leading: list[str] = []
        for segment in self.template.split("/"):
            if "{" in segment:
                break
            leading.append(segment)
        return "/".join(leading)

    def lane_path(self, epic: EpicId | None, feature: FeatureId) -> str:
        if "{epic}" in self.template and epic is None:
            raise ValueError("the layout names {epic} and the feature has no epic")
        path = self.template.replace("{feature}", feature.text)
        if epic is not None:
            path = path.replace("{epic}", epic.text)
        return path


def layout_template(template: str) -> Built[Layout] | Refused:
    defects = layout_defects(template)
    if defects:
        return refusal_of(defects)
    return Built(Layout(template))


def _root_of(lanes_root: str) -> str:
    """The folder of lanes.root as one path. The check of the key admitted it, so a refusal of its parts is a programming error."""
    parts = lanes_root_parts(lanes_root)
    if isinstance(parts, ArgumentRefused):
        raise ValueError(
            f"lanes.root {lanes_root!r} reached the layout without its check"
        )
    return "/".join(parts)


def layout_in_effect(configured: str | None, lanes_root: str) -> str:
    """The lane layout in effect: the configured template as written, or the default built from lanes.root."""
    if configured is not None:
        return configured
    return f"{_root_of(lanes_root)}/{LANE_TAIL}"


def _shown(folder: str) -> str:
    return folder if folder else "the repository root"


def lane_root_defects(configured: str | None, lanes_root: str) -> tuple[Defect, ...]:
    """The defects of lanes.root and an explicit lanes.layout that disagree, all reported in one pass.

    nwdes places each lane under lanes.root. nwwork places it under the leading segments of lanes.layout before its
    first placeholder, so the two must be the same folder. A root that holds braces cannot be written in the template,
    which has no escape, so nwwork refuses it. A layout with a syntax defect is judged by layout_template at start.
    """
    root = _root_of(lanes_root)
    if re.search(r"[{}]", root):
        return (
            Defect(
                f"LanesRootBraces: {LANES_ROOT} = {lanes_root!r}",
                "The lane layout reads braces as placeholders and has no way to write a brace in a folder name, so nwwork cannot place a lane under this root.",
                f"Set {LANES_ROOT} in the file that declares it to a folder name without braces, such as work-team.",
            ),
        )
    if configured is None or layout_defects(configured):
        return ()
    written = Layout(configured).root
    if written == root:
        return ()
    return (
        Defect(
            f"LayoutRootMismatch: {KEY} = {configured!r} puts lanes under {_shown(written)}, but {LANES_ROOT} = {lanes_root!r} puts them under {_shown(root)}",
            "nwdes places each lane under lanes.root, so one lane would have two places: one under each key.",
            f"Set {KEY} in the file that declares it to start with {root}, as {root}/{{epic}}/{{feature}}, or remove the {KEY} line so the default under {LANES_ROOT} applies.",
        ),
    )
