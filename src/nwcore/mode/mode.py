"""A workflow as a value: its steps in declared order, and the questions the legacy Schema answers about them.

A Mode exists only through Mode.parse, which reads the bytes of a legacy workflow file and refuses a defective one with
the legacy wording of its first defect. The answers are pure functions of the steps: no file, environment variable or
clock is read here.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from nwcore.domain.configuration.common_keys import EXAMINE_SIZES, REVIEW_SLICE_SIZES
from nwcore.domain.rigor.limit_keys import LimitKeys
from nwcore.domain.sizes.size_rules import SizeRules
from nwcore.mode.api_tables import ApiTables
from nwcore.mode.declared_order import declared_order
from nwcore.mode.field_kind import FieldKind
from nwcore.mode.legacy_refusal import legacy_refusal
from nwcore.mode.parameter_kind import ParameterKind
from nwcore.mode.role_cycle_rules import check_role_cycle_tables
from nwcore.mode.workflow_file import read_workflow_file
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from nwcore.domain.sizes.size import Size
    from nwcore.mode.check_decl import CheckDecl
    from nwcore.mode.field_spec import FieldSpec
    from nwcore.mode.judge_decl import JudgeDecl
    from nwcore.mode.kind_registry import KindRegistry
    from nwcore.mode.step_spec import StepSpec


def _pair(value: object, what: str) -> tuple[object, object]:
    """The two items of a pair, read from any sequence of length two (a list or a tuple). A text is not a pair here: a string of
    two characters would otherwise read as two names."""
    if isinstance(value, (str, bytes)):
        raise TypeError(f"{what} is {value!r}: it must be a pair, not a text")
    try:
        items = tuple(value)  # type: ignore[call-overload]
    except TypeError:
        raise TypeError(f"{what} is {value!r}: it must be a pair") from None
    if len(items) != 2:
        raise TypeError(
            f"{what} is {value!r}: it must hold two items, not {len(items)}"
        )
    return items[0], items[1]


def _entry(entry: object) -> tuple[tuple[str, str], ParameterKind]:
    """One parameter kind, as a fresh ((step id, field name), kind): the names are text, the kind a ParameterKind."""
    key, kind = _pair(entry, "a parameter kind entry")
    step_id, name = _pair(key, "the key of a parameter kind entry")
    if not (isinstance(step_id, str) and isinstance(name, str)):
        raise TypeError(
            f"the key of a parameter kind entry is {(step_id, name)!r}: both parts must be text"
        )
    if not isinstance(kind, ParameterKind):
        raise TypeError(
            f"the kind of a parameter kind entry is {kind!r}: it must be a ParameterKind"
        )
    return (step_id, name), kind


SIZE_KEYS = frozenset({EXAMINE_SIZES, REVIEW_SLICE_SIZES})


def _undeclared_sizes_key(mode: Mode) -> Refused | None:
    """The refusal of a step whose sizes key is not a size list the catalog holds, or which the schema's [reads] does not list."""
    for step in mode.steps:
        key = step.sizes_key
        if key is None:
            continue
        if key not in SIZE_KEYS:
            return legacy_refusal(
                f"step '{step.id}' names sizes_key '{key}', which is not a size list the catalog holds"
            )
        if key not in mode.api.reads:
            return legacy_refusal(
                f"step '{step.id}' reads {key}, which [reads] does not list: add {key} to the keys of [reads] in the schema"
            )
    return None


@dataclass(frozen=True)
class Mode:
    steps: tuple[StepSpec, ...]
    api: ApiTables = field(default_factory=ApiTables)
    # The kind of each template-declared parameter, keyed by the (step id, field name) of the field its tag declares: a kind belongs to
    # that field, never to a name, so a same-named field of another step has none. A tuple of pairs keeps the Mode hashable. The legacy
    # step and field data never carry it: a kind is a fact of the second mode's templates, read here, not on a field.
    parameter_kinds: tuple[tuple[tuple[str, str], ParameterKind], ...] = ()
    # The size rule in effect for the project's sizes keys: the built-in one until Mode.resolved gives the project's lists.
    size_rules: SizeRules = field(default_factory=SizeRules.built_in)

    def __post_init__(self) -> None:
        """Own the representation of the parameter kinds. Whatever iterable the caller passed (a list, a tuple, a generator, of pairs
        of pairs) is read once into a fresh tuple of ((step id, field name), kind) tuples, each name checked as text and each kind as a
        ParameterKind. Only that new tuple is stored: the caller's containers are never aliased, so the Mode stays hashable and immutable
        by construction, and a later change to the caller's objects cannot change what kind_of answers."""
        owned = tuple(_entry(entry) for entry in self.parameter_kinds)
        object.__setattr__(self, "parameter_kinds", owned)

    @classmethod
    def parse(
        cls,
        raw_bytes: bytes,
        source_path: str,
        registry: KindRegistry,
        limit_keys: frozenset[str] = LimitKeys.names(),
    ) -> Built[Mode] | Refused:
        """The mode of the bytes; limit_keys are the catalog names a cycle may bind, read by the cross-check of the tables."""
        outcome = read_workflow_file(raw_bytes, source_path, registry)
        if isinstance(outcome, Refused):
            return outcome
        steps, tables = outcome.value
        mode = cls(declared_order(steps), tables)
        undeclared = _undeclared_sizes_key(mode)
        if undeclared is not None:
            return undeclared
        return check_role_cycle_tables(mode, limit_keys)

    def resolved(self, rules: SizeRules) -> Mode:
        """The mode with each step that names a sizes key given the sizes that key holds in rules, and rules kept as the size rule in effect."""
        declared = rules.declared()
        steps = tuple(
            replace(step, sizes=frozenset(declared[step.sizes_key]), sizes_key=None)
            if step.sizes_key is not None
            else step
            for step in self.steps
        )
        return replace(self, steps=steps, size_rules=rules)

    @property
    def ids(self) -> tuple[str, ...]:
        return tuple(step.id for step in self.steps)

    @property
    def sized(self) -> bool:
        return any(step.sizes is not None for step in self.steps)

    @property
    def has_pauses(self) -> bool:
        return any(step.pauses for step in self.steps)

    def find(self, step_id: str) -> StepSpec | None:
        return next((step for step in self.steps if step.id == step_id), None)

    def kind_of(self, step_id: str, name: str) -> ParameterKind | None:
        """The kind a template tag declares for the field `name` of step `step_id`, or None when no tag declares that field."""
        return next(
            (kind for key, kind in self.parameter_kinds if key == (step_id, name)),
            None,
        )

    def declares(self, kind: FieldKind) -> bool:
        return any(field.kind is kind for step in self.steps for field in step.fields)

    def due_ids(self, size: Size | None) -> tuple[str, ...]:
        return tuple(step.id for step in self.steps if step.is_due_for(size))

    def is_due(self, step_id: str, size: Size | None) -> bool:
        step = self.find(step_id)
        return step is not None and step.is_due_for(size)

    def pauses_after(self, step_id: str, size: Size | None) -> bool:
        step = self.find(step_id)
        return step is not None and step.pauses_for(size)

    def checks_of(self, step_id: str) -> tuple[CheckDecl, ...]:
        """The judge checks of a step, in the order they run."""
        own = (check for check in self.api.checks if check.step == step_id)
        return tuple(sorted(own, key=lambda check: check.order))

    def judge(self, judge_id: str) -> JudgeDecl:
        """The declared judge with that id; the reader refuses a check that names a judge no row declares."""
        return next(decl for decl in self.api.judges if decl.id == judge_id)

    def effective_needs(self, step_id: str, size: Size | None) -> tuple[str, ...]:
        """The due steps a step waits for: its needs, and through a need the size skips, the needs of that need."""
        found: list[str] = []
        for need in self._require(step_id).needs:
            if self.is_due(need, size):
                if need not in found:
                    found.append(need)
                continue
            for through in self.effective_needs(need, size):
                if through not in found:
                    found.append(through)
        return tuple(found)

    def next_due(self, recorded: frozenset[str], size: Size | None) -> str | None:
        """The first step, in declared order, that the size makes due, is not recorded yet, and waits for nothing unrecorded."""
        return next(
            (
                step.id
                for step in self.steps
                if step.is_due_for(size)
                and step.id not in recorded
                and all(
                    need in recorded for need in self.effective_needs(step.id, size)
                )
            ),
            None,
        )

    def closing_step(self, size: Size | None) -> str | None:
        """The last due step of a delivery of the size, when the workflow declares sizes."""
        if not self.sized or size is None:
            return None
        due = self.due_ids(size)
        return due[-1] if due else None

    def missing_due(
        self, recorded: frozenset[str], size: Size | None, *, leaving_out: str
    ) -> tuple[str, ...]:
        return tuple(
            step_id
            for step_id in self.due_ids(size)
            if step_id not in recorded and step_id != leaving_out
        )

    def green_step(self) -> StepSpec | None:
        """The first step whose required command must pass: the record of it shows the change green."""
        return next(
            (
                step
                for step in self.steps
                if any(
                    field.kind is FieldKind.COMMAND
                    and field.required
                    and field.expect == "pass"
                    and field.runs_on is None
                    for field in step.fields
                )
            ),
            None,
        )

    def field_of(self, step_id: str, field_name: str) -> FieldSpec:
        field = self._require(step_id).field(field_name)
        if field is None:
            raise ValueError(f"the schema has no field '{step_id}.{field_name}'")
        return field

    def _require(self, step_id: str) -> StepSpec:
        step = self.find(step_id)
        if step is None:
            raise KeyError(step_id)
        return step
