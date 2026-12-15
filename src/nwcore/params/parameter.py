"""One declared input of a step, read at a size: its name and form, and whether a delivery of that size must give it.

A parameter is required when its field is required, or when the size is one of the sizes the field lists as required.
The declaration carries both sources, so one admission decides them; the legacy recorder checks the second source after
admission.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.admission import FieldDeclaration
from nwcore.mode.parameter_kind import ParameterKind
from nwcore.params.parameter_form import ParameterForm
from nwcore.params.untagged import UNTAGGED


if TYPE_CHECKING:
    from nwcore.domain.sizes.size import Size
    from nwcore.mode.field_spec import FieldSpec
    from nwcore.params.untagged import Untagged


@dataclass(frozen=True)
class Parameter:
    field: FieldSpec
    size: Size | None
    # Required: a parameter is built with the mode's answer for its field, a tag's kind or UNTAGGED. There is no default to fall back on,
    # and __post_init__ refuses any other value at construction, so no reader ever sees one.
    kind: ParameterKind | Untagged

    def __post_init__(self) -> None:
        if self.kind is UNTAGGED or isinstance(self.kind, ParameterKind):
            return
        raise TypeError(
            f"the kind of parameter {self.field.name!r} is {self.kind!r}: a parameter holds a tag's kind or UNTAGGED"
        )

    @property
    def tag(self) -> ParameterKind | None:
        """The kind a template tag declares, or None for an untagged parameter. The one reader of the kind: every renderer and
        builder reads it here, and the construction guard has already refused any value that is neither a kind nor UNTAGGED."""
        return None if self.kind is UNTAGGED else self.kind

    @property
    def name(self) -> str:
        return self.field.name

    @property
    def form(self) -> ParameterForm:
        return ParameterForm.of(self.field.kind)

    @property
    def required(self) -> bool:
        return self.field.required or (
            self.size is not None and self.size in self.field.required_sizes
        )

    def as_declaration(self) -> FieldDeclaration:
        return FieldDeclaration(
            name=self.name,
            repeated=self.form.repeated,
            required=self.required,
            min_items=self.field.min_items,
            max_items=self.field.max_items,
        )
