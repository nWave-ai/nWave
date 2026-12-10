"""How a schema step is handed to nwcore admission, and how the first defect it decides is worded as a refusal.

The declaration nwcore admission decides against is built by the record engine from the workflow mode. Admission decides
every defect of a record; the refusal the executor sees names the first of them, worded here with the step's own help and
fields, exactly as the refusal read before the admission moved to nwcore. The characterization goldens pin that text, so
the other defects are decided and kept but not yet shown.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.admission import DefectKind, FieldDefect
from nwexpress.domain.fault import Fault
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from nwcore.mode import StepSpec
    from nwcore.result.defect import Defect
    from nwcore.result.refusal import Refusal as CoreRefusal
    from nwexpress.domain.field import Field


class StepAdmission:
    @staticmethod
    def refusal_of(step: StepSpec, refusal: CoreRefusal) -> Refusal:
        return StepAdmission._refusal_of_defect(step, refusal.first)

    @staticmethod
    def _refusal_of_defect(step: StepSpec, defect: Defect) -> Refusal:
        assert isinstance(defect, FieldDefect)
        name = defect.origin
        kind = defect.kind
        if kind is DefectKind.UNKNOWN_NAME:
            declared = ", ".join(field.name for field in step.fields) or "none"
            return Refusal(
                refusal_id=RefusalId.PART_INVALID,
                what=f"step '{step.id}' has no field '{name}'",
                why=f"the fields of '{step.id}' are: {declared}",
                field=name,
                fault=Fault.UNKNOWN_NAME,
            )
        from nwexpress.domain.field import Field

        spec = step.field(name)
        assert spec is not None, f"admission named the undeclared field '{name}'"
        return StepAdmission._field_refusal(Field.of(spec), defect)

    @staticmethod
    def _field_refusal(field: Field, defect: FieldDefect) -> Refusal:
        name = field.name
        match defect.kind:
            case DefectKind.DUPLICATE:
                return field.refuse(
                    RefusalId.PART_INVALID,
                    f"field '{name}' was given more than once",
                    fault=Fault.DUPLICATE,
                )
            case DefectKind.SCALAR_FOR_REPEATED:
                return field.refuse(
                    RefusalId.PART_INVALID,
                    f"field '{name}' takes --item {name}=VALUE, not --{name} VALUE",
                    fault=Fault.WRONG_FORM,
                )
            case DefectKind.ITEMS_FOR_SCALAR:
                return field.refuse(
                    RefusalId.PART_INVALID,
                    f"field '{name}' takes --{name} VALUE, not --item",
                    fault=Fault.WRONG_FORM,
                )
            case DefectKind.MISSING:
                return field.refuse_missing()
            case DefectKind.TOO_FEW_ITEMS:
                return field.refuse(
                    RefusalId.PART_INVALID,
                    f"field '{name}' needs at least {field.min_items} item(s), got {defect.count}",
                )
            case DefectKind.TOO_MANY_ITEMS:
                return field.refuse(
                    RefusalId.PART_INVALID,
                    f"field '{name}' takes at most {field.max_items} item(s), got {defect.count}",
                    rejected=defect.rejected,
                )
            case DefectKind.BLANK_ITEM:
                return field.refuse(
                    RefusalId.PART_INVALID,
                    f"field '{name}' has an empty item",
                    rejected=defect.rejected,
                    fault=Fault.SYNTAX,
                )
        raise AssertionError(f"no refusal is worded for {defect.kind}")
