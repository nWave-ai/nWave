"""The workflow mode: a legacy workflow file as a value, built only through Mode.parse.

A shadow leaf: no production code calls it yet. It imports no other repository package, reads no file, environment
variable or clock, and depends on the standard library and the nwcore result algebra only.
"""

from nwcore.domain.sizes.size import Size
from nwcore.mode.field_kind import FieldKind
from nwcore.mode.field_rules import PRE_FEATURE, REFACTOR
from nwcore.mode.field_spec import FieldSpec
from nwcore.mode.kind_registry import CORE_KINDS, KindRegistry
from nwcore.mode.mode import Mode
from nwcore.mode.run_mode import CHOICES, RunMode
from nwcore.mode.skill_name import SkillName
from nwcore.mode.step_spec import StepSpec


__all__ = [
    "CHOICES",
    "CORE_KINDS",
    "PRE_FEATURE",
    "REFACTOR",
    "FieldKind",
    "FieldSpec",
    "KindRegistry",
    "Mode",
    "RunMode",
    "Size",
    "SkillName",
    "StepSpec",
]
