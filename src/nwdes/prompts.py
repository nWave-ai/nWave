"""Role-source projections and staged prompt preparation; the prompt text is bound by the nwcore template engine."""

from __future__ import annotations

import posixpath
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from enum import Enum
from functools import partial
from types import MappingProxyType
from typing import TYPE_CHECKING

from nwcore.application.flow.prepare_prompt import (
    prepare_prompt as prepare_fields,
)
from nwcore.application.flow.prepare_prompt import unregistered_sources
from nwcore.application.flow.refuse_flags import missing_required_flag, refused_flags
from nwcore.application.flow.select_recipe import select_recipe
from nwcore.binding.bind import Dual
from nwcore.configuration.resolve_line import resolve_line
from nwcore.domain.documents.adr.render_adr_list import render_adr_list
from nwcore.domain.documents.fact_references import handoff_fact_references
from nwcore.domain.documents.field_render import render_field, render_with
from nwcore.domain.documents.path_index import path_index
from nwcore.domain.documents.path_labels import relative_path
from nwcore.domain.flow.selected_recipe import SelectedRecipe
from nwcore.domain.flow.selection_outcome import SelectionOutcome
from nwcore.domain.schema.spec_builders import enum
from nwcore.domain.schema.spec_projection import only, project
from nwcore.domain.schema.unavailable import unavailable
from nwcore.domain.schema.unavailable_input import UnavailableInput
from nwcore.examine.describe import examine_level_line
from nwcore.record.empty import EMPTY
from nwcore.record.record import Record
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwcore.review.frozen_questions import QUESTION_CATALOG
from nwcore.review.question_list import QuestionList
from nwcore.review.question_size import QuestionSize
from nwcore.review.render_questions import render_questions
from nwcore.template import recipe_binding, render
from nwcore.template.printed import Printed
from nwcore.text.escaping import escaped
from nwcore.text.fence import fenced
from nwcore.text.inline_code import inline
from nwdes import diagrams, documents, grammar, packets, prompt_recipes
from nwdes import handoff as model
from nwdes.configuration import keys
from nwdes.configuration.recipe_wording import DECLARE_CONSUMER, USE_TABLE
from nwdes.schema_engine import LINE_BOUNDARY, invalid


if TYPE_CHECKING:
    from nwcore.domain.flow.recipe_decl import RecipeDecl
    from nwcore.domain.rigor.limits import Limits
    from nwcore.examine.workspace.examination_workspace import ExaminationWorkspace


class JevAuthorization(Enum):
    AUTHORIZED = "authorized"
    UNAUTHORIZED = "unauthorized"


# Consent nobody declared: Jev is authorized by default; an explicit refusal still wins.
JEV_DEFAULT = JevAuthorization.AUTHORIZED


@dataclass(frozen=True)
class BaselineFailure:
    id: str
    owner: str


@dataclass(frozen=True)
class Inputs:
    role: str | None
    repo_root: str | None
    handoff: str | None
    slice: str | None = None
    task: str | None = None
    phase: str | None = None
    diff: str | None = None
    root_input: str | None = None
    jev: JevAuthorization | None = JEV_DEFAULT
    baseline_failures: tuple[BaselineFailure, ...] = ()
    workspace: ExaminationWorkspace | None = None
    commit: str | None = None
    touched: str | None = None
    review_rounds: str | None = None
    model_fact: str | None = None
    readable_brief: str | None = None
    examine_level: str | None = None
    examine_level_source: str | None = None
    limits: Limits | None = None
    rewalk: tuple[str, ...] | None = None
    review_rows: frozenset[str] | None = None


# The feature-wide subjects: judged on the feature's handoff, with no commit to review.
COMMITLESS_REVIEW_SUBJECTS = ("design", "requirements")


_TEMPLATE_DIRECTORY = "nWave/templates/architect-handoff/"
_INPUT_NAMES = frozenset(Inputs.__dataclass_fields__)
_PATHS = frozenset(model.SCHEMA_PATHS)
CONSUMERS = MappingProxyType(
    {
        path: (
            "handoff.parse",
            "handoff.serialize",
            *(
                recipe.id + "." + source.placeholder
                for recipe in prompt_recipes.recipes()
                for source in prompt_recipes.sources(recipe)
                if source.kind == "path"
                and (path == source.name or path.startswith(source.name + "."))
            ),
        )
        for path in model.SCHEMA_PATHS
    }
)
_NONE = Printed("None.")


def _dual(printed):
    """The engine value of a printed field: its whole text for a plain placeholder, its items for a list filter."""
    return Dual(printed.whole, tuple(printed.items or ()))


_EXAMINE_REWORK_RULE = "Each examine finding repaired here becomes an oracle test the acceptance designer authors, RED before the repair and GREEN after."


def _problem(kind, name, why, how=USE_TABLE):
    return recipe_binding.problem(kind, name, why, how)


_QUESTION_CATALOG = QUESTION_CATALOG
_QUESTION_LIST_NAMES = frozenset(name.value for name in QuestionList)


def _question_text(list_name, size, only=None):
    rendered = render_questions(
        _QUESTION_CATALOG, (QuestionList(list_name),), size, only
    )
    if isinstance(rendered, Refused):
        raise RuntimeError(rendered.defects[0].what)
    return rendered.value.rstrip("\n")


def known_source(kind, name):
    if kind == "path":
        return name in _PATHS
    if kind in ("input", "role"):
        return name in _INPUT_NAMES
    if kind == "derivation":
        return name in _DERIVATIONS
    if kind == "questions":
        return name in _QUESTION_LIST_NAMES
    return False


def _task_remedy(role):
    """The concrete --task choices this role accepts, as a HOW line."""
    tasks = tuple(
        dict.fromkeys(recipe.task for recipe in prompt_recipes.role_index()[role])
    )
    named = tuple(f"--task {task}" for task in tasks if task is not None)
    if None not in tasks:
        return "Use " + " or ".join(named) + " for this role."
    if not named:
        return "Omit --task: this role's bundle takes no task."
    return "Use " + " or ".join(("omit --task", *named)) + " for this role."


def recipe_for(role, task=None, phase=None):
    if role is None:
        return checked(None, (model.missing_flag("role"),))
    effective = "discuss" if role == "nw-product-owner" and task is None else task
    selection = select_recipe(
        prompt_recipes.candidates_for(role), effective, phase is not None
    )
    if isinstance(selection, SelectedRecipe):
        return Built(selection.recipe)
    if selection.outcome is SelectionOutcome.UNKNOWN_ROLE:
        return checked(
            None, (_problem("InconsistentFacts", "--role", "Unknown role."),)
        )
    return checked(
        None,
        (
            _problem(
                "InconsistentFacts",
                "--task",
                "This role has no such task.",
                _task_remedy(role),
            ),
        ),
    )


def template_path(recipe):
    return _TEMPLATE_DIRECTORY + prompt_recipes.template(recipe)


def _slot(value, name):
    if isinstance(value, UnavailableInput):
        return value
    if value is None:
        return None
    return value.get(name) if isinstance(value, Mapping) else getattr(value, name, None)


def _part(previous, name):
    return previous.part(name) if previous is not None else None


def _target(previous, identity):
    references = previous.references if previous is not None else None
    if (
        references is None
        or references.slices is None
        or not model._reference_available(identity, references)
    ):
        return None
    slices = _slot(_part(previous, "product"), "slices")
    if isinstance(slices, UnavailableInput):
        return None
    selected = next(
        (row for row in (slices or ()) if _slot(row, "id") == identity), None
    )
    lookup_unit = selected if selected is not None else slices
    if unavailable(lookup_unit) is not None:
        return None
    return checked(identity, model._slice_problems(identity, references))


_FLAG_ORDER = (
    "slice",
    "phase",
    "diff",
    "commit",
    "observation",
    "observation-file",
    "baseline-failure",
    "root-context",
)
_RECIPE_FLAGS = frozenset(name for name in _FLAG_ORDER if name != "root-context")
_GATHERED_FLAGS = frozenset(("observation", "observation-file"))


def _admission(recipe, provided):
    admitted = prompt_recipes.admitted(recipe) & _RECIPE_FLAGS
    examines = recipe.id == "examine.user-v1"
    order = (
        _FLAG_ORDER
        if examines
        else tuple(name for name in _FLAG_ORDER if name != "root-context")
    )
    gathered = _GATHERED_FLAGS | {"root-context"} if examines else _GATHERED_FLAGS
    problems = tuple(
        packets.self_gathered("--" + refusal.name)
        if refusal.gathered
        else _problem(
            "InconsistentFacts",
            "--" + refusal.name,
            "This recipe has no source for this flag.",
            f"Use only the recipe flags admitted by {recipe.id}: "
            + (", ".join("--" + flag for flag in sorted(admitted)) or "none")
            + ".",
        )
        for refusal in refused_flags(order, admitted, frozenset(provided), gathered)
    )
    return (
        admitted,
        (
            *problems,
            *(
                (model.missing_flag("slice"),)
                if missing_required_flag(
                    "slice", admitted, frozenset(provided), recipe.optional
                )
                else ()
            ),
        ),
    )


@dataclass(frozen=True)
class _Inspection:
    inputs: Inputs
    previous: model.HandoffInput | None
    template: str | UnavailableInput | None
    provided: frozenset[str]
    policy: object
    problems: tuple[Defect, ...] = ()
    recipe_id: str | None = None


@dataclass(frozen=True)
class PreparedPrompt:
    recipe: RecipeDecl
    handoff: model.Handoff
    inputs: Inputs
    template: str
    policy: object

    def build(self):
        return _render_ready(self)


def _problems_of(result):
    return result.defects if isinstance(result, Refused) else ()


def _root_problems(value):
    return (
        (
            _problem(
                "InconsistentFacts",
                "--repo-root",
                "The printed root contains a line boundary.",
            ),
        )
        if value is not None
        and (not isinstance(value, str) or LINE_BOUNDARY.search(value))
        else ()
    )


def review_rounds_line(repository, global_, review):
    """Pure: the bundle value, the rounds and their source as the nwcore resolver gives them."""
    rounds, source = review.resolve(repository, global_)
    return f"{rounds} ({source})"


def model_fact_line(role, repository, global_):
    """Pure: the per-role model line, project over global, or none declared."""
    for runtime, source in ((repository, "project"), (global_, "global")):
        if isinstance(runtime, dict):
            roles = runtime.get("roles")
            if isinstance(roles, dict):
                pair = roles.get(role)
                if isinstance(pair, dict):
                    return (
                        f"model {role}: {pair.get('provider')}/{pair.get('model')}"
                        f" ({source})"
                    )
    return f"model {role}: none declared in project or global"


READABLE_BRIEF_CLOSING_ROLES = ("po.charter-v1", "design.architect-v10")


def readable_brief_line(enabled, language, source):
    """Pure: the closing role's brief instruction, empty when disabled."""
    if not enabled:
        return ""
    return (
        "readable brief: produce the readable HTML brief for this feature with "
        f"the nwdes renderer, language {language} "
        f"(documents.readable_brief: {source}); every Mermaid diagram in it declares "
        f"one %% alt: line and at most {diagrams.NODE_LIMIT} distinct nodes"
    )


def resolved_jev(flag, repository, global_):
    """Pure: the flag wins, then the repository tier, then the global tier, then the default."""
    return resolve_line(flag, repository, global_, JEV_DEFAULT.value)


def _jev_problems(value):
    return (
        ()
        if isinstance(value, JevAuthorization)
        else (
            _problem(
                "PartInvalid",
                "--jev",
                "The authorization is not a declared Jev choice.",
                "Supply --jev authorized or --jev unauthorized on nwdes prompt.",
            ),
        )
    )


def _baseline_problems(failures):
    return tuple(
        _problem(
            "PartInvalid",
            f"--baseline-failure {position} {name}",
            "A baseline failure id and owner must each be non-empty single-line text.",
            "Supply --baseline-failure ID OWNER with two non-empty single-line values.",
        )
        for position, failure in enumerate(failures, 1)
        for name, value in (("id", failure.id), ("owner", failure.owner))
        if not isinstance(value, str)
        or not value.strip()
        or LINE_BOUNDARY.search(value)
    )


def _handoff_problems(inputs, previous):
    if inputs.handoff is None:
        return (model.missing_flag("handoff"),)
    if previous is None:
        return (
            _problem(
                "MissingFact",
                "--handoff " + inputs.handoff,
                "The named handoff does not exist.",
            ),
        )
    return _problems_of(previous.result)


def load_template_problems(template, recipe):
    """The load-time check of a recipe's template: the text loaded for the recipe must bind against its declared holes.

    It runs when the template is loaded for a prompt, before any value is bound. It refuses a template that is
    missing, unreadable, or whose placeholders differ from the recipe's sources (the comparison check_coverage made),
    and reports the recipe's own load problems with it.
    """
    if isinstance(template, UnavailableInput):
        return (template.defect,)
    if template is None:
        return (
            _problem(
                "AssetMissing",
                template_path(recipe),
                "The installed template does not exist.",
            ),
        )
    return (
        *recipe_binding.binding_problems(
            template,
            tuple(source.placeholder for source in prompt_recipes.sources(recipe)),
            recipe.id + ".",
            USE_TABLE,
        ),
        *_RECIPE_LOAD_PROBLEMS[recipe.id],
    )


def _design_problems(target, previous, prefactoring):
    if not isinstance(target, Built):
        return _problems_of(target)
    design = _slot(_slot(_part(previous, "design"), "slices"), target.value)
    if design is None:
        return (
            _problem(
                "MissingFact",
                "design.slices." + target.value,
                "The slice has no design.",
            ),
        )
    return (
        (
            _problem(
                "InconsistentFacts",
                "--phase",
                "This slice has no prefactoring move.",
            ),
        )
        if prefactoring
        and not isinstance(design, UnavailableInput)
        and _slot(design, "prefactoring") is None
        else ()
    )


def _charter_design_problems(previous):
    references = previous.references if previous is not None else None
    if references is None or references.slices is None:
        return ()
    return tuple(
        defect
        for identity in references.slices
        for defect in _design_problems(Built(identity), previous, False)
    )


_PACKET_KINDS = MappingProxyType(
    {
        "packet/examine": packets.PacketKind.Examine,
        "packet/review": packets.PacketKind.Review,
    }
)


def _packet_problems(inspection, recipe):
    if not any(
        source.name == "packet/examine" for source in prompt_recipes.sources(recipe)
    ):
        return ()
    previous = inspection.previous if inspection.inputs.handoff is not None else None
    return packets.examination_problems(previous)


def _promise_problems(recipe, previous, target):
    if previous is None:
        return ()
    if recipe.id == "examine.expectations-v1":
        promises = _slot(_part(previous, "product"), "promises")
        path = "product.promises"
        how = "Record public promises with nwdes product promise add and product close, then rebuild the bundle."
    elif recipe.id in ("oracle.atd-v4", "review.atd-v1") and isinstance(target, Built):
        design = _slot(_slot(_part(previous, "design"), "slices"), target.value)
        if design is None or isinstance(design, UnavailableInput):
            return ()
        promises = _slot(_slot(design, "public_oracle"), "promises")
        path = f"design.slices.{target.value}.public_oracle.promises"
        how = "Supply nwdes slice set --promise TEXT for this slice, then rebuild the bundle."
    else:
        return ()
    return (
        (
            _problem(
                "MissingFact",
                path,
                "This bundle needs at least one public promise to observe.",
                how,
            ),
        )
        if promises is None or promises == ()
        else ()
    )


def _prose_problems(recipe, previous, target):
    """The acceptance designer writes an oracle, which a prose-only slice does not carry."""
    if (
        recipe.id != "oracle.atd-v4"
        or previous is None
        or not isinstance(target, Built)
    ):
        return ()
    design = _slot(_slot(_part(previous, "design"), "slices"), target.value)
    if not isinstance(design, Mapping) or not model.is_prose_only(design):
        return ()
    return (
        _problem(
            "InconsistentFacts",
            f"design.slices.{target.value}",
            "Every target of this slice is a prose asset, so it has no oracle for the "
            "acceptance designer to write; EXAMINE and the whole-candidate review verify its prose.",
            "Do not run nw-acceptance-designer for this slice; craft the prose and let EXAMINE "
            "verify it, or name a machine-contract source file as a target to write an oracle.",
        ),
    )


def _recipe_problems(inspection, recipe, scalar):
    inputs, previous = inspection.inputs, inspection.previous
    admitted, admission_problems = _admission(recipe, inspection.provided)
    target = (
        _target(previous, scalar.value)
        if "slice" in admitted
        and "slice" in inspection.provided
        and isinstance(scalar, Built)
        else None
    )
    return (
        *(
            (
                _problem(
                    "InconsistentFacts",
                    "recipe",
                    "The requested recipe differs from the role, task and phase.",
                ),
            )
            if inspection.recipe_id is not None and recipe.id != inspection.recipe_id
            else ()
        ),
        *load_template_problems(inspection.template, recipe),
        *admission_problems,
        *(
            (invalid("--phase", "Unknown prefactoring phase."),)
            if "phase" in admitted
            and inputs.phase not in ("before-move", "after-move-before-behavior")
            else ()
        ),
        *_design_problems(target, previous, "phase" in admitted),
        *(
            _charter_design_problems(previous)
            if prompt_recipes.checks_all_slice_designs(recipe)
            else ()
        ),
        *_promise_problems(recipe, previous, target),
        *_prose_problems(recipe, previous, target),
        *(
            (model.missing_flag("commit"),)
            if recipe.review_subject not in (None, *COMMITLESS_REVIEW_SUBJECTS)
            and inputs.commit is None
            else ()
        ),
        *_packet_problems(inspection, recipe),
        *(
            (
                _problem(
                    "MissingFact",
                    "expectations",
                    "The handoff has no fixed expectation set.",
                ),
            )
            if recipe.id == "review.atd-v1"
            and previous is not None
            and _part(previous, "expectations") is None
            else ()
        ),
    )


def _prepare(inspection):
    inputs, previous = inspection.inputs, inspection.previous
    selected = recipe_for(inputs.role, inputs.task, inputs.phase)
    scalar = model.parse_slice_id(inputs.slice)
    problems = (
        *inspection.problems,
        *_problems_of(selected),
        *_root_problems(inputs.repo_root),
        *_jev_problems(inputs.jev),
        *_baseline_problems(inputs.baseline_failures),
        *_handoff_problems(inputs, previous),
        *_problems_of(scalar),
        *_CONSUMER_PROBLEMS,
        *(
            _recipe_problems(inspection, selected.value, scalar)
            if isinstance(selected, Built)
            else ()
        ),
    )
    refusal = checked(None, problems)
    if isinstance(refusal, Refused):
        return refusal
    return Built(
        PreparedPrompt(
            selected.value,
            previous.result.value,
            inputs,
            inspection.template,
            inspection.policy,
        )
    )


def _provided(flags):
    return frozenset(
        (
            *(
                name
                for name in ("slice", "phase", "diff", "commit")
                if flags.get(name) is not None
            ),
            *(("observation",) if flags.get("observation") else ()),
            *(("baseline-failure",) if flags.get("baseline_failure") else ()),
            *(("root-context",) if flags.get("root_context") is not None else ()),
        )
    )


def _diff(flags, raw):
    if flags.get("diff") is None:
        return None, ()
    if isinstance(raw, UnavailableInput):
        return None, (raw.defect,)
    if raw is None:
        return None, (
            _problem(
                "MissingFact",
                "--diff " + flags["diff"],
                "The named diff does not exist.",
            ),
        )
    try:
        return raw.decode("utf-8"), ()
    except UnicodeError as error:
        return None, (
            _problem(
                "InputUnreadable",
                "--diff " + flags["diff"],
                str(error),
                "Supply a readable UTF-8 diff.",
            ),
        )


def prepare_prompt(flags, previous, diff, template, policy):
    refusal = examination_admission(flags)
    if refusal:
        return checked(None, refusal)
    diff_text, problems = _diff(flags, diff)
    raw_jev = flags.get(keys.JEV)
    jev = (
        JEV_DEFAULT
        if raw_jev is None
        else next(
            (value for value in JevAuthorization if value.value == raw_jev),
            None,
        )
    )
    inputs = Inputs(
        role=flags.get("role"),
        repo_root=flags.get("repo_root"),
        handoff=flags.get("handoff"),
        slice=flags.get("slice"),
        task=flags.get("task"),
        phase=flags.get("phase"),
        diff=diff_text,
        root_input=flags.get("root_context"),
        jev=jev,
        baseline_failures=tuple(
            BaselineFailure(identity, owner)
            for identity, owner in flags.get("baseline_failure", ())
        ),
        workspace=flags.get("workspace"),
        commit=flags.get("commit"),
        touched=flags.get("touched", touched_files(diff_text)),
        review_rounds=flags.get("review_rounds"),
        model_fact=flags.get("model_fact"),
        readable_brief=flags.get("readable_brief"),
        examine_level=flags.get("examine_level"),
        examine_level_source=flags.get("examine_level_source"),
        limits=flags.get("limits"),
    )
    return _prepare(
        _Inspection(
            inputs,
            previous if inputs.handoff is not None else None,
            template,
            _provided(flags),
            policy,
            problems,
        )
    )


def render_prompt(recipe_id, handoff, inputs, template, policy):
    provided = _provided(
        {
            "slice": inputs.slice,
            "phase": inputs.phase,
            "diff": inputs.diff,
            "commit": inputs.commit,
            "baseline_failure": inputs.baseline_failures,
            "root_context": inputs.root_input,
        }
    )
    prepared = _prepare(
        _Inspection(
            inputs,
            model.HandoffInput(Built(handoff), handoff._references),
            template,
            provided,
            policy,
            recipe_id=recipe_id,
        )
    )
    return prepared if isinstance(prepared, Refused) else prepared.value.build()


def examination_admission(flags):
    selected = recipe_for(flags.get("role"), flags.get("task"), flags.get("phase"))
    return packets.examination_admission(
        {**flags, "kind": "examine"}
        if isinstance(selected, Built) and selected.value.id == "examine.user-v1"
        else flags
    )


def touched_files(diff):
    return "\n".join(
        dict.fromkeys(
            path
            for old, new in re.findall(r"(?m)^diff --git a/(.*?) b/(.+)$", diff or "")
            for path in (old, new)
        )
    )


_OBLIGATION_KEYS = (
    "decisions",
    "constraints",
    "reuse",
    "impact",
    "agreement",
    "boundaries",
    "claims",
    "states",
    "closure",
    "risks",
)
_PROPERTY_KEYS = (
    "laws",
    "observations",
    "equality",
    "constructors",
    "refuted",
    "models",
)
_CRAFT_KEYS = (
    "decisions",
    "reuse",
    "impact",
    "agreement",
    "boundaries",
    "observations",
    "equality",
    "constructors",
    "laws",
    "claims",
    "states",
    "models",
    "architectural_tests",
    "contract_tests",
)
_OBLIGATIONS = only(model.RECORDS, _OBLIGATION_KEYS)
_PROPERTIES = only(model.RECORDS, _PROPERTY_KEYS)
_REVIEW_PROPERTIES = only(packets.REVIEW_RECORDS, _PROPERTY_KEYS)
_CRAFT_LAW = only(model.LAW, ("statement", "owner"))
_CRAFT_MODEL = only(
    model.MODEL,
    ("atoms", "properties"),
    **{
        name: replace(
            model.MODEL.index[name],
            members=(
                only(model.MODEL.index[name].members[0], ("name", "symbol", "site")),
            ),
        )
        for name in ("atoms", "properties")
    },
)
_STATE = model.RECORDS.index["states"].members[0]
_CRAFT_STATE = only(_STATE, ("kind", "state"), kind=enum("Admitted", "Excluded"))
_CRAFT_RECORDS = only(
    model.RECORDS,
    _CRAFT_KEYS,
    laws=replace(model.RECORDS.index["laws"], members=(_CRAFT_LAW,)),
    states=replace(model.RECORDS.index["states"], members=(_CRAFT_STATE,)),
    models=replace(model.RECORDS.index["models"], members=(_CRAFT_MODEL,)),
)


def _summary_spec(spec):
    if spec is model.MODEL:
        return packets.MODEL_SUMMARY
    if spec.kind in ("array", "table"):
        return replace(spec, members=(_summary_spec(spec.members[0]),))
    if spec.kind in ("record", "choice"):
        members = spec.members
        if spec.identity:
            text = next((name for name, child in members if child.kind == "text"), None)
            if text is not None:
                spec = only(spec, (text,))
                members = spec.members
        return replace(
            spec, members=tuple((name, _summary_spec(child)) for name, child in members)
        )
    return spec


_CURRENT_DESIGN = _summary_spec(
    only(model.CANONICAL_SCHEMAS["design"], ("paradigm", "shared", "slices"))
)
_ADRS = model.CANONICAL_SCHEMAS["design"].index["adrs"]
_COMMANDS = model.SLICE_DESIGN.index["verification"]


def reach(handoff, slice):
    product = handoff.product or EMPTY
    own = ((handoff.design or EMPTY).get("slices") or EMPTY).get(slice) or EMPTY
    promises = frozenset((own.get("public_oracle") or EMPTY).get("promises", ()))
    return model._prune(
        handoff,
        work=EMPTY,
        counters=EMPTY,
        product=Record(
            (
                *(
                    (name, value)
                    for name, value in product.items()
                    if name not in ("slices", "promises")
                ),
                (
                    "promises",
                    tuple(
                        row
                        for row in product.get("promises", ())
                        if row["id"] in promises
                    ),
                ),
                (
                    "slices",
                    tuple(
                        row for row in product.get("slices", ()) if row["id"] == slice
                    ),
                ),
            )
        ),
        design=model.project_design(handoff.design, slice),
        acceptance=Record(((slice, handoff.acceptance[slice]),))
        if slice in handoff.acceptance
        else EMPTY,
        expectations=None,
        charter=None,
        examination=EMPTY,
    )


def craft_view(handoff, slice):
    return _craft_view(reach(handoff, slice), slice)


def _craft_view(reached, slice):
    design = reached.design or EMPTY
    scoped = (design.get("slices") or EMPTY).get(slice) or EMPTY
    own = Record(
        (("records", project(_CRAFT_RECORDS, scoped.get("records") or EMPTY)),)
    )
    return model._prune(
        reached,
        product=None,
        design=Record(
            (
                (
                    "shared",
                    project(
                        _shared_spec(_CRAFT_RECORDS),
                        design.get("shared") or EMPTY,
                    ),
                ),
                ("slices", Record(((slice, own),))),
            )
        ),
    )


def _at_path(handoff, path, inputs):
    value, spec = handoff, model.HANDOFF_INPUT
    for part in path.replace("[]", ".[]").split("."):
        if spec.kind == "array":
            value = next(
                (row for row in value or () if row.get("id") == inputs.slice), None
            )
            spec = spec.members[0]
        elif spec.kind == "table":
            value = _slot(value, inputs.slice)
            spec = spec.members[0]
        else:
            if spec.kind == "choice":
                spec = next(
                    alternative
                    for _, alternative in spec.members
                    if part in alternative.index
                )
            spec = spec.index[part]
            value = _slot(value, part)
    return spec, value


def _text_printer(facts, compact):
    """The tool's text slot printer: the fact a slot names, fenced as the render mode asks."""
    language = "" if compact else "text"
    return lambda identity: fenced(facts[identity], language=language)


def _printed(spec, value, facts):
    if value in (None, (), EMPTY):
        return _NONE
    if spec is model.WORK:
        rework = value.get("rework")
        tail = (
            "Rework:\nDelta:\n"
            + fenced(facts[rework["delta"]], language="")
            + "Reason:\n"
            + fenced(facts[rework["reason"]], language="")
            if rework is not None
            else "Rework: None."
        )
        return Printed(
            "Size: "
            + value["size"]
            + "\nValue:\n"
            + fenced(facts[value["value"]], language="")
            + tail
        )
    if spec is model.PUBLIC_ORACLE:
        return Printed(
            "".join(
                label + ":\n" + fenced(facts[value[name]], language="")
                for label, name in (
                    ("Stimulus", "stimulus"),
                    ("Expected", "expected"),
                    ("Falsifier", "falsifier"),
                )
            )
            + "Promises: "
            + (
                ", ".join(escaped(identity) for identity in value["promises"])
                if value.get("promises")
                else "None."
            )
        )
    if spec.kind == "array" and spec.members[0] is model.TARGET:
        items = tuple(
            inline(row["path"])
            + " "
            + row["change"]
            + (
                "\n" + fenced(facts[row["reason"]], language="")
                if row.get("reason") is not None
                else ""
            )
            for row in value
        )
        return Printed("\n".join(items), items)
    if spec is _ADRS:
        items = tuple(render_adr_list((row,)).rstrip("\n") for row in value)
        return Printed("\n".join(items), items)
    if spec.kind == "array":
        if spec.members[0].kind == "command":
            whole = render_with(
                documents.FIELD_WORDING, _text_printer(facts, False), spec, value
            ).rstrip("\n")
            return Printed(whole, (whole,))
        items = tuple(
            render_with(
                documents.FIELD_WORDING,
                _text_printer(facts, True),
                spec,
                (child,),
                compact=True,
            ).rstrip("\n")
            for child in value
        )
        return Printed("\n".join(items), items)
    return Printed(
        render_with(
            documents.FIELD_WORDING,
            _text_printer(facts, True),
            spec,
            value,
            compact=True,
        ).rstrip("\n")
    )


def _shared_spec(spec):
    return replace(
        spec,
        members=tuple(
            (
                name,
                model.SHARED_RECORDS.index[name]
                if name in ("decisions", "constraints")
                else child,
            )
            for name, child in spec.members
        ),
    )


def _print_parts(spec, handoff, slice, facts):
    design = handoff.design or EMPTY
    parts = (
        (_shared_spec(spec), design.get("shared") or EMPTY),
        (
            spec,
            ((design.get("slices") or EMPTY).get(slice) or EMPTY).get("records")
            or EMPTY,
        ),
    )
    items = tuple(
        render_field(
            documents.FIELD_WORDING, part_spec, part, facts, compact=True
        ).rstrip("\n")
        for part_spec, part in parts
        if any(part.get(name) for name, _ in part_spec.members)
    )
    return Printed("\n".join(items) or "None.", items)


_SIBLINGS = MappingProxyType(
    {
        "po": (),
        "architect": ("brief.md",),
        "atd": ("brief.md", "architecture.md"),
        "prefactor": ("brief.md", "architecture.md"),
        "craft": ("brief.md", "architecture.md", "acceptance.md"),
        "review": ("brief.md", "architecture.md", "acceptance.md"),
    }
)


@dataclass(frozen=True)
class _View:
    plan: PreparedPrompt
    reached: model.Handoff | None
    craft: model.Handoff | None
    owed: tuple = ()
    fixed: tuple = ()


def _authority(family, view):
    directory = posixpath.dirname(view.plan.inputs.handoff)
    paths = tuple(
        relative_path(posixpath.join(directory, sibling), view.plan.inputs.repo_root)
        for sibling in _SIBLINGS[family]
    )
    items = tuple("- " + inline(path) for path in paths)
    return Printed(path_index(tuple(("-", path) for path in paths)).rstrip("\n"), items)


def _header_text(inputs, *extra):
    """The one header line: review rounds, model line, readable brief and any extra part, empty parts omitted."""
    rounds = f"review rounds: {inputs.review_rounds}" if inputs.review_rounds else ""
    parts = (rounds, inputs.model_fact or "", inputs.readable_brief or "", *extra)
    return "; ".join(part for part in parts if part)


def _recorded_size(handoff):
    """The Request size the handoff records, or None while it is not recorded."""
    size = handoff.work.get("size")
    return None if size is None else QuestionSize(size)


def request_size_text(size):
    """The one line that states the Request size the questions are filtered by, or that none is recorded."""
    if size is None:
        return "Request size: not recorded; every question is shown."
    return f"Request size: {size.value}; a question is shown at this size when its sizes name it."


def _request_size(view):
    return Printed(request_size_text(_recorded_size(view.plan.handoff)))


def _header(view):
    return Printed(_header_text(view.plan.inputs))


def _header_with_baseline(view):
    failures = view.plan.inputs.baseline_failures
    listed = "; ".join(f"{item.id} owned by {item.owner}" for item in failures)
    return Printed(
        _header_text(view.plan.inputs, f"known baseline failures: {listed or 'None.'}")
    )


def _current(kind, view):
    handoff = view.plan.handoff
    if not handoff.work.get("rework"):
        return _NONE
    return _printed(
        model.PRODUCT if kind == "product" else _CURRENT_DESIGN,
        getattr(handoff, kind),
        handoff.facts,
    )


def _design(view):
    return ((view.plan.handoff.design or EMPTY).get("slices") or EMPTY).get(
        view.plan.inputs.slice
    ) or EMPTY


def _implementation_mode(view):
    if model.is_prose_only(_design(view)):
        return Printed(
            "Prose-only slice: it records no oracle and no verification; implement the prose "
            "and let EXAMINE verify it."
        )
    return Printed(
        "Implement against the declared immutable oracle; the host supplies baseline evidence under FROM THE ROOT."
        if _design(view).get("targets")
        else "No product changes authorized; preserve the public observation without product edits."
    )


# The crafter's one Jev line at the point of decision: guidance for the role, never a gate.
_JEV_DECISION = MappingProxyType(
    {
        JevAuthorization.AUTHORIZED: (
            "Did you settle a choice by reading alone and skip Jev as unnecessary? "
            "That is the wrong default: ask Jev now, or, if no choice stayed open, write "
            "typesafe: no open choice in the craft close diagnostic."
        ),
        JevAuthorization.UNAUTHORIZED: (
            "Jev is refused for this call: ask it nothing and say so in the craft close "
            "diagnostic."
        ),
    }
)


def _jev_decision(view):
    return Printed(_JEV_DECISION[view.plan.inputs.jev])


def _verification(prefactoring, view):
    design = _design(view)
    commands = (
        (design.get("prefactoring") or EMPTY).get("verification")
        if prefactoring
        else model.slice_verification(view.plan.handoff.design, view.plan.inputs.slice)
    )
    return _printed(_COMMANDS, commands, view.plan.handoff.facts)


def _reachable_field(field, view):
    reached = view.reached if view.reached is not None else view.plan.handoff
    return _print_parts(
        only(model.RECORDS, (field,)), reached, view.plan.inputs.slice, reached.facts
    )


def _properties(spec, view):
    return _print_parts(
        spec,
        view.reached,
        view.plan.inputs.slice,
        view.reached.facts,
    )


_SCOPE = only(model.PRODUCT, ("scope_in", "scope_out"))


def _obligations(view):
    handoff, reached, inputs = view.plan.handoff, view.reached, view.plan.inputs
    own = (
        _printed(_SCOPE, handoff.product, handoff.facts)
        if any((handoff.product or EMPTY).get(name) for name, _ in _SCOPE.members)
        else _NONE
    )
    records = _print_parts(_OBLIGATIONS, reached, inputs.slice, reached.facts)
    items = tuple(value for value in (own.whole, records.whole) if value != "None.")
    return Printed("\n".join(items) or "None.", items)


def _owed(view):
    items = tuple(
        line
        for entry, details in view.owed
        for line in (entry, *(f"  {d}" for d in details))
    )
    return Printed("\n".join(items) or "None.", items)


def _acceptance_index(view):
    plan = view.plan
    return Printed(
        documents.acceptance_index(
            plan.handoff.scope,
            plan.inputs.slice,
            plan.handoff.acceptance.get(plan.inputs.slice, ()),
            handoff_argument=relative_path(plan.inputs.handoff, plan.inputs.repo_root),
        ).rstrip("\n")
    )


def _craft_obligations(view):
    craft, inputs = view.craft, view.plan.inputs
    records = _print_parts(_CRAFT_RECORDS, craft, inputs.slice, craft.facts)
    acceptance = _acceptance_index(view)
    items = tuple(
        value for value in (records.whole, acceptance.whole) if value != "None."
    )
    return Printed("\n".join(items) or "None.", items)


def _packet(kind, view):
    plan = view.plan
    result = (
        packets.examine(
            plan.handoff, workspace=plan.inputs.workspace, rewalk=plan.inputs.rewalk
        )
        if kind is packets.PacketKind.Examine
        else packets.review(
            plan.handoff,
            (),
            plan.inputs.diff,
            handoff_argument=relative_path(plan.inputs.handoff, plan.inputs.repo_root),
            slice_id=plan.inputs.slice,
        )
    )
    return Printed(result.value)


def _charter_slices(view):
    handoff = view.plan.handoff
    designs = (handoff.design or EMPTY).get("slices") or EMPTY
    return Printed(
        "".join(
            "### "
            + escaped(intent["id"])
            + "\n\nObservation:\n"
            + fenced(handoff.facts[intent["observation"]], language="")
            + "\nPublic start recipe:\n"
            + (
                fenced(handoff.facts[oracle["stimulus"]], language="")
                if oracle is not None and "stimulus" in oracle
                else "None.\n"
            )
            for intent in (handoff.product or EMPTY).get("slices", ())
            for oracle in ((designs.get(intent["id"]) or EMPTY).get("public_oracle"),)
        )
        or "None."
    )


def recording_kind(recipe):
    return {
        "po.discuss-v1": "product",
        "design.architect-v10": "design",
        "oracle.atd-v4": "acceptance",
        "examine.expectations-v1": "expectations",
        "po.charter-v1": "charter",
        "examine.user-v1": "examine",
        "craft.impl-v4": "craft",
        "craft.prefactor-v4": "craft",
        "review.atd-v1": "review",
        "review.craft-v1": "review",
        "review.design-v1": "review",
        "review.requirements-v1": "review",
    }[recipe.id]


def _bundle_scope(handoff):
    scope = handoff.scope
    if scope.kind in ("Feature", "Epic"):
        return scope.kind.lower(), scope.id
    return None


def _verb_reference(recipe, inputs, handoff, policy):
    kind = recording_kind(recipe)
    revision = (
        "Revision: open --from-current only revises authority that is already published, never as the first call of a first recording (the first add/set/remove creates the draft); retain unchanged rows, remove replaced rows before adding. Reference existing ids only.\n"
        if kind not in ("craft", "review")
        else ""
    )
    scope = ""
    if recipe.review_subject is not None:
        subject = (
            recipe.slice_review_subject
            if inputs.slice is not None and recipe.slice_review_subject is not None
            else recipe.review_subject
        )
        scope = (
            " Record scope: --subject "
            + subject
            + (" --slice " + inputs.slice if inputs.slice is not None else "")
        )
    scoped = _bundle_scope(handoff)
    binding = (
        ()
        if scoped is None or kind not in ("examine", "review")
        else (
            "Scope identity for every recording command: --"
            + scoped[0]
            + " "
            + scoped[1]
            + ".",
            *(
                (
                    "Commit owned files with: "
                    + grammar.commit_example(scoped, inputs.role),
                )
                if inputs.role is not None
                else ()
            ),
        )
    )
    recording = (
        "Bash; stated directory/scope/slice. First edit creates draft; close publishes/removes; abort removes. nwdes owns ids/JSON; no manual drafts/handoff or prose."
        + scope,
        "Refusal keeps draft: retry, no replay. Missing facts/authorization/checks: nonaccepted; name prerequisite/owner/remedy.",
        *binding,
    )
    return (
        revision
        + "\n".join(recording)
        + "\n\n"
        + grammar.describe(
            kind, role=inputs.role, policy=policy, subject=recipe.review_subject
        )
    )


def _examine_name(inputs):
    return inputs.examine_level or inputs.limits.examine.default


def _examine_level_text(view):
    inputs = view.plan.inputs
    source = inputs.examine_level_source or "built-in default"
    return Printed(
        examine_level_line(inputs.limits.examine, _examine_name(inputs), source)
    )


def _examine_rework(view):
    handoff = view.plan.handoff
    _, work = _at_path(handoff, "product.slices[].work", view.plan.inputs)
    if handoff.work.get("rework") or _slot(work, "rework"):
        return Printed(_EXAMINE_REWORK_RULE)
    return _NONE


def _expectation_form(view):
    """The fixed expectation form: one block per row with its id, promises, text, lacuna and level (A26)."""
    return Printed(packets.expectation_form(view.plan.handoff))


def _standing_requests(view):
    """The standing requests of every examination: the examine list of the question data, one line per row (A26).

    The examine rows carry no sizes, so every size prints them; the shared helper reads the catalog once for the module.
    """
    return Printed(_question_text("examine", None))


def _verb(member):
    return model.recording_verb(member)


def _fixed(view):
    """The user's Confirmed product decisions, quoted verbatim as FIXED lines in the architect bundle."""
    if not view.fixed:
        return _NONE
    return Printed(
        "\n".join(
            [FIXED_RULE, *(f"FIXED: {text}" for text in view.fixed)],
        )
    )


FIXED_RULE = "FIXED by the owner: do not change. Propose a change only as a labelled REQUEST TO OWNER."


def _confirmed_decisions(handoff):
    """The raw text of each Confirmed product decision, read before fact references replace it."""
    return model.confirmed_decision_texts(handoff.product, handoff.facts)


def _asks(view):
    """The role's asks from the policy: each asked member's sentence, verb, accepted values, shape and example."""
    policy = view.plan.policy
    blocks = []
    for name in policy.asks.get(view.plan.inputs.role, ()):
        member = policy.members[name]
        lines = [
            member.ask.replace("{verb}", _verb(name)).replace(
                "{not_applicable}",
                "design not-applicable add --analysis " + name + " --reason TEXT",
            ),
            "Example locator: " + member.example + ".",
        ]
        if member.minimum:
            lines.append(
                f"Required: at least {member.minimum} recorded; without it nwdes refuses with MissingFact naming {name}."
            )
        blocks.append("\n".join(lines))
    return Printed("\n\n".join(blocks)) if blocks else _NONE


_DERIVATIONS = MappingProxyType(
    {
        **{"authority/" + family: partial(_authority, family) for family in _SIBLINGS},
        "header": _header,
        "request_size": _request_size,
        "header_with_baseline": _header_with_baseline,
        **{name: partial(_packet, kind) for name, kind in _PACKET_KINDS.items()},
        "current_product": partial(_current, "product"),
        "current_design": partial(_current, "design"),
        "implementation_mode": _implementation_mode,
        "jev_decision": _jev_decision,
        "verification": partial(_verification, False),
        "prefactoring_verification": partial(_verification, True),
        "reach.constraints": partial(_reachable_field, "constraints"),
        "reach.architectural_tests": partial(_reachable_field, "architectural_tests"),
        "reach.contract_tests": partial(_reachable_field, "contract_tests"),
        "atd_owed": _owed,
        "atd_properties": partial(_properties, _PROPERTIES),
        "review_properties": partial(_properties, _REVIEW_PROPERTIES),
        "atd_obligations": _obligations,
        "craft_view": _craft_obligations,
        "acceptance_index": _acceptance_index,
        "charter_slices": _charter_slices,
        "examine_level_line": _examine_level_text,
        "asks": _asks,
        "fixed": _fixed,
        "examine_rework": _examine_rework,
        "expectation_form": _expectation_form,
        "questions_examine": _standing_requests,
    }
)
if frozenset(_DERIVATIONS) != prompt_recipes.PROMPT_DERIVATIONS:
    raise RuntimeError(
        "WHAT: the derivations nwdes registers for its prompts differ from the names the flow pack may name. "
        "WHY: a recipe row names a derivation the composition root must bind to a function. "
        "HOW: register the missing name in prompts.py _DERIVATIONS, or remove it from layout.PROMPT_DERIVATIONS."
    )

# Catalog data is immutable: each recipe's sources and their declaration are checked once, when the module loads.
_RECIPE_DECLARATIONS = MappingProxyType(
    {
        recipe.id: recipe_binding.recipe_declaration(
            recipe.id, prompt_recipes.sources(recipe)
        )
        for recipe in prompt_recipes.recipes()
    }
)
_RECIPE_LOAD_PROBLEMS = MappingProxyType(
    {
        recipe.id: tuple(
            recipe_binding.recipe_load_problems(
                recipe.id,
                prompt_recipes.sources(recipe),
                prompt_recipes.canonical_sources(recipe.id),
                known_source,
                USE_TABLE,
            )
        )
        for recipe in prompt_recipes.recipes()
    }
)
_CONSUMER_PROBLEMS = _problems_of(
    recipe_binding.check_consumers(model.SCHEMA_PATHS, CONSUMERS, DECLARE_CONSUMER)
)


def _derivation_fetcher(function, view):
    """The fetcher of one registered derivation: the function reads the view the recipe is prepared over."""
    return lambda decl: function(view)


def _unregistered_defect(source):
    return Defect(
        f"the recipe source '{source.id}' names the derivation '{source.derive}', which nothing registers",
        "a source is fetched only by the function the composition root registers for its derivation name",
        f"register '{source.derive}' at the composition root, or name a registered derivation in the row '{source.id}' of the flow pack",
        origin=f"derivation {source.id}",
    )


def _render_ready(plan):
    owed = (
        model.owed_obligation_texts(
            plan.handoff.design, plan.handoff.facts, plan.inputs.slice
        )
        if plan.inputs.slice is not None
        else ()
    )
    fixed = _confirmed_decisions(plan.handoff)
    references = (
        handoff_fact_references(plan.handoff, (plan.inputs, plan.template))
        if any(
            source.placeholder == "baseline_failures"
            for source in prompt_recipes.sources(plan.recipe)
        )
        else None
    )
    if references is not None:
        plan = replace(plan, handoff=references.project(plan.handoff))
    reached = (
        reach(plan.handoff, plan.inputs.slice)
        if plan.inputs.slice is not None
        else None
    )
    craft = (
        _craft_view(reached, plan.inputs.slice)
        if any(
            source.name == "craft_view"
            for source in prompt_recipes.sources(plan.recipe)
        )
        else None
    )
    view = _View(plan, reached, craft, owed, fixed)

    def field(source):
        if source.kind in ("input", "role"):
            value = getattr(plan.inputs, source.name)
            if source.name == "slice":
                return Printed(escaped(value))
            if source.name == keys.JEV:
                return Printed(value.value)
            if source.name == "diff":
                return (
                    Printed(fenced(value).rstrip("\n")) if value is not None else _NONE
                )
            return Printed(value if value is not None else "None.")
        if source.kind == "questions":
            return Printed(
                _question_text(
                    source.name, _recorded_size(plan.handoff), plan.inputs.review_rows
                )
            )
        if source.kind == "path":
            projected = (
                reached
                if reached is not None and source.name == "product.promises"
                else plan.handoff
            )
            spec, value = _at_path(projected, source.name, plan.inputs)
            if (
                reached is not None
                and source.name == "expectations"
                and value is not None
            ):
                promises = frozenset(
                    row["id"] for row in (reached.product or EMPTY).get("promises", ())
                )
                value = Record(
                    (
                        (
                            "rows",
                            tuple(
                                row
                                for row in value.get("rows", ())
                                if not row.get("promises")
                                or promises.intersection(row["promises"])
                            ),
                        ),
                    )
                )
            return _printed(spec, value, plan.handoff.facts)
        raise AssertionError(
            f"WHAT: field reads only the source kinds, and {source.name} is a derivation. "
            "WHY: each derivation is fetched by its registered function. "
            "HOW: route the source through the fetchers of _render_ready."
        )

    def fetch(decl):
        return field(prompt_recipes.source_of(decl))

    fetchers = {
        **dict.fromkeys(prompt_recipes.PROMPT_SOURCE_KINDS, fetch),
        **{
            name: _derivation_fetcher(function, view)
            for name, function in _DERIVATIONS.items()
        },
    }
    sources = prompt_recipes.derivations_of(plan.recipe)
    missing = unregistered_sources(sources, fetchers)
    if missing:
        return checked(None, (_unregistered_defect(source) for source in missing))
    prepared = prepare_fields(sources, fetchers)
    bound = render(
        _RECIPE_DECLARATIONS[plan.recipe.id].value,
        plan.template,
        {placeholder: _dual(printed) for placeholder, printed in prepared.items()},
        {},
    )
    if not isinstance(bound, Built):
        return bound
    text = references.expand(bound.value) if references is not None else bound.value
    return Built(
        text.rstrip()
        + "\n\n"
        + _verb_reference(plan.recipe, plan.inputs, plan.handoff, plan.policy)
    )
