"""A flow pack of api = 2 as one frozen value: its steps and api tables, and every new table in file order.

The new tables are declared and cross-checked here; no table is executed. Each verb, admit, rule, recipe, derivation,
projection, section and receipt is data a later slice interprets.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.flow.admit_decl import AdmitDecl
    from nwcore.domain.flow.derivation_decl import DerivationDecl
    from nwcore.domain.flow.flow_record import FlowRecord
    from nwcore.domain.flow.flow_refusal import FlowRefusal
    from nwcore.domain.flow.projection_decl import ProjectionDecl
    from nwcore.domain.flow.receipt_decl import ReceiptDecl
    from nwcore.domain.flow.recipe_decl import RecipeDecl
    from nwcore.domain.flow.rule import Rule
    from nwcore.domain.flow.section_decl import SectionDecl
    from nwcore.domain.flow.verb_decl import VerbDecl
    from nwcore.mode.api_tables import ApiTables
    from nwcore.mode.step_spec import StepSpec


@dataclass(frozen=True)
class Flow:
    steps: tuple[StepSpec, ...]
    tables: ApiTables
    records: tuple[FlowRecord, ...]
    refusals: tuple[FlowRefusal, ...]
    verbs: tuple[VerbDecl, ...]
    admits: tuple[AdmitDecl, ...]
    rules: tuple[Rule, ...]
    recipes: tuple[RecipeDecl, ...]
    derivations: tuple[DerivationDecl, ...]
    projections: tuple[ProjectionDecl, ...]
    sections: tuple[SectionDecl, ...]
    receipts: tuple[ReceiptDecl, ...]
