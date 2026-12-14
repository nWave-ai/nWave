"""Command grammar and generated references for role value verbs."""

import shlex
from dataclasses import dataclass

from nwcore.domain.command_catalog.argument import Argument
from nwcore.domain.command_catalog.command import Command
from nwcore.domain.command_catalog.render_module import render_catalog_module
from nwcore.domain.command_catalog.root_vocabulary import ROOT_ARGUMENTS, ROOT_REFUSALS
from nwcore.domain.command_catalog.shared_flags import SHARED_FLAGS
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused
from nwdes import commit_types, drafts
from nwdes.configuration import keys
from nwdes.configuration.verb_reads import (
    RESOLVED_BY_FIXED_ROW,
    VALIDATED_BY_FIXED_ROW,
    role_reads,
)


@dataclass(frozen=True)
class Verb:
    name: str
    actions: tuple[str | None, ...] = ()


SINGLE_OPTIONS = (
    "repo-root",
    "project-root",
    "global-config",
    "feature",
    "epic",
    "request",
    "size",
    "value",
    "slice",
    "delta",
    "reason",
    "observation",
    "paradigm",
    "oracle",
    "report",
    "mutants",
    "stimulus",
    "expected",
    "falsifier",
    "previous",
    "new",
)
REPEATED_OPTIONS = (
    "handoff",
    "command",
    "support",
    "create",
    "extend",
    "promise",
    "cites",
    "decision",
    "constraint",
)

PROMPT_OPTIONS = (
    "role",
    "handoff",
    "task",
    "slice",
    "phase",
    "diff",
    "commit",
    "class-decision",
    "owner-decision",
    "root-context",
    "repo-root",
    keys.JEV,
)
RETIRED_ARGUMENTS = ("--observation", "--observation-file")


def retired(argv):
    return tuple(
        name
        for name in RETIRED_ARGUMENTS
        if any(token == name or token.startswith(name + "=") for token in argv)
    )


PACKET_OPTIONS = ("kind", "handoff", "diff", "root-context")
PROGRAM = "nwdes"
PRODUCT_VALUE_AUDIT = (
    "GDP-9: Does every slice contribute to this one value, or did you bundle unrelated "
    "outcomes? Do not answer yes by default. Split unrelated outcomes into a separate "
    "nwdes feature new."
)


MEASURE_OPTIONS = (
    "requests",
    "host-sessions",
    "rework",
    "objective-minutes",
    "candidate",
    "repo-root",
    "project-root",
    "global-config",
    "feature",
    "epic",
)


def _role_example(kind, verb, scope=("feature", "search"), role=None, subject=None):
    alternatives = frozenset(
        field.choices[0] for field in verb.fields if field.required and field.choices
    )
    selectors = frozenset(
        names[0]
        for names in verb.exclusive
        if names in (("shared", "in"), ("at", "id"), ("id", "at"))
    )
    defaults = {
        scope[0]: scope[1],
        **({"role": role} if role is not None else {}),
        "slice": "S1",
        "in": "S1",
        "expectation": "E1",
        "promise": "P1",
        "covers": "P1",
        "observation": "O1",
        "command": "make test",
        "verification": "make test",
        "subject": subject or "candidate",
    }

    def argument(field):
        if field.spec.kind == "boolean":
            return "--" + field.name
        value = defaults.get(
            field.name,
            field.choices[0]
            if field.choices
            else "1"
            if field.spec.kind == "integer"
            else "Value",
        )
        return "--" + field.name + " " + shlex.quote(value)

    return (
        "nwdes "
        + kind
        + " "
        + verb.name
        + " "
        + " ".join(
            argument(field)
            for field in verb.fields
            if field.required
            or field.name == scope[0]
            or (kind == "craft" and verb.name == "close" and field.name == "role")
            or field.name in selectors
            or field.alternative in alternatives
        )
    )


def _role_commands(kind, policy=None):
    return tuple(
        Command(
            PROGRAM,
            kind,
            verb.name,
            "Close the design draft. Retain accepted ADRs through design adr add --key KEY with unchanged body; replace explicitly with --supersedes KEY and an Accepted successor."
            if kind == "design" and verb.name == "close"
            else "Revise a published review record with open --from-current, never as the first call of a first recording. The draft starts with no observations: each observation is bound to the commit that recorded it. Record the observations again for the reviewed bytes with review observation add. The published record keeps its findings; its earlier observations stay in git history."
            if kind == "review" and verb.name == "open"
            else "Revise authority that is already published with open --from-current, never as the first call of a first recording; the first add/set/remove creates the draft."
            if verb.name == "open"
            else "Link this slice to existing Request promises; --promise is required and repeatable. Add a justified promise with nwdes product promise add, or split unrelated outcomes into a separate nwdes feature new."
            if kind == "product" and verb.name in ("slice add", "slice set")
            else "Record role values through nwdes-owned drafts.",
            tuple(
                Argument(
                    "--" + field.name,
                    ROOT_DEFAULTS.get(field.name)
                    or (
                        (
                            "required; "
                            if field.required
                            else "optional; omitted leaves the field absent or its collection empty; "
                        )
                        + (
                            ", ".join(field.choices)
                            if field.choices
                            else field.spec.kind
                        )
                    )
                    + ("; repeatable" if field.repeated else "")
                    + (
                        "; also accepts --" + field.name + "-file PATH"
                        if field.text
                        else ""
                    ),
                )
                for field in verb.fields
            ),
            (
                *ROLE_REFUSALS,
                *(
                    DESIGN_REFUSALS
                    if kind == "design" and verb.name == "close"
                    else (
                        (
                            "UncoveredPromise",
                            "the revised set leaves a promise without an expectation",
                        ),
                        (
                            "EmptyLacuna",
                            "a new or changed expectation row states no lacuna",
                        ),
                        (
                            "RowRewritten",
                            "a fixed row changed or left the set without an unmet expectation_defect verdict",
                        ),
                    )
                    if kind == "expectations" and verb.name == "close"
                    else (
                        (
                            "UncitedVerdict",
                            "a verdict cites no recorded observation; record it with examine observation add and cite --observation",
                        ),
                    )
                    if kind == "examine" and verb.name == "close"
                    else ()
                ),
            ),
            _role_example(kind, verb),
        )
        for verb in drafts.role_verbs(kind, policy)
    )


_RECORDS_HELD: dict[int, tuple[object, tuple]] = {}


def _role_records(policy=None):
    """The role command records under one policy, built once per distinct policy."""
    held = _RECORDS_HELD.get(id(policy))
    if held is not None and held[0] is policy:
        return held[1]
    built = tuple(
        command
        for kind in drafts.KINDS
        for command in (
            *_role_commands(kind, policy),
            *(EXAMINATION_COMMANDS if kind == "examine" else ()),
        )
    )
    _RECORDS_HELD[id(policy)] = (policy, built)
    return built


def commands(policy=None):
    """The grammar records under one policy: the base records when no policy is given."""
    return (*_FIXED_COMMANDS, *_role_records(policy))


def configuration_reads(verb, action):
    """The configuration keys the view of one command reads: a fixed row's own list with its validated keys, else a role
    verb's by its role table.

    The fixed rows are checked first: examine is both a draft kind and a fixed verb with probe and read rows.
    """
    for row in (*_FIXED_COMMANDS, *EXAMINATION_COMMANDS):
        if row.verb == verb and row.action == action:
            return (
                *row.reads,
                *VALIDATED_BY_FIXED_ROW.get((verb, action), ()),
                *RESOLVED_BY_FIXED_ROW.get((verb, action), ()),
            )
    return role_reads(verb, action) if verb in drafts.KINDS else ()


DATA_SOURCE = "src/nwdes/grammar.toml"
DATA_MODULE = "src/nwdes/grammar_data.py"
DATA_COMMAND = "python -m nwdes.shell.generate_grammar_data"


def render_data(toml_text):
    """The generated grammar module for one text of the source: pure, so the drift law compares it in memory."""
    return render_catalog_module(
        toml_text,
        source=DATA_SOURCE,
        regenerate=DATA_COMMAND,
        prepend={
            "argument": {**ROOT_ARGUMENTS, **SHARED_FLAGS},
            "refusal": ROOT_REFUSALS,
        },
    )


_BOUND_NAMES = (
    "VERBS",
    "ROOT_CONTEXT_HELP",
    "ROOT_DEFAULTS",
    "ROLE_REFUSALS",
    "DESIGN_REFUSALS",
    "EXAMINATION_COMMANDS",
    "_FIXED_COMMANDS",
    "COMMANDS",
)


def bind(catalog):
    """Bind the read command catalog into this module's names. The composition root calls it once, before any
    grammar name is read: the catalog is the generated grammar_data module, read there and never at import."""
    global ROOT_CONTEXT_HELP, ROOT_DEFAULTS, ROLE_REFUSALS, DESIGN_REFUSALS
    global EXAMINATION_COMMANDS, _FIXED_COMMANDS, COMMANDS, VERBS
    ROOT_CONTEXT_HELP = catalog.argument("root_context").meaning
    ROOT_DEFAULTS = {
        "repo-root": catalog.argument("repo_root").meaning,
        "project-root": catalog.argument("project_root").meaning,
    }
    ROLE_REFUSALS = catalog.group("role_refusals")
    DESIGN_REFUSALS = catalog.group("design_refusals")
    EXAMINATION_COMMANDS = catalog.examinations
    _FIXED_COMMANDS = catalog.commands
    VERBS = _verbs(catalog)
    COMMANDS = commands()


def _verb_actions(recorded):
    """The actions of a verb in record order. A bare record (action None) is kept, as None, only beside named actions: a
    verb whose bare form takes an optional action, such as document, accepts both; a verb with only a bare record has none."""
    named = tuple(action for action in recorded if action is not None)
    return tuple(recorded) if named and None in recorded else named


def _verbs(catalog):
    """The verbs the parser accepts, in grammar order: the command verbs of the catalog with their actions, then each
    draft kind with its role verbs and its examination actions. The help records come from the same catalog and drafts."""
    recorded: dict[str, list[str | None]] = {}
    for record in catalog.commands:
        recorded.setdefault(record.verb, []).append(record.action)
    return (
        *(Verb(name, _verb_actions(actions)) for name, actions in recorded.items()),
        *(
            Verb(
                kind,
                (
                    *(verb.name for verb in drafts.role_verbs(kind)),
                    *(
                        record.action
                        for record in catalog.examinations
                        if record.verb == kind
                    ),
                ),
            )
            for kind in drafts.KINDS
        ),
    )


def __getattr__(name):
    if name in _BOUND_NAMES:
        raise RuntimeError(
            f"WHAT: nwdes.grammar.{name} is read before the command catalog is bound. "
            "WHY: the catalog is bound from the generated grammar_data module at the composition root, not at import. "
            "HOW: call nwdes.shell.grammar_catalog.ensure_bound() before reading the grammar."
        )
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def policy_notice(defects):
    """The NOTE that opens a draft verb's help when the distributed policy did not load: the
    cause's WHAT and WHY, then the HOW, and what the base text leaves out."""
    causes = "; ".join(f"{d.what} ({d.why})" for d in defects)
    fixes = " ".join(d.how for d in defects)
    return (
        f"NOTE: base grammar only; the distributed policy did not load: {causes}. "
        "WHY: covers and promises are shown with the base requirement, so the close may ask "
        f"more than this help shows. HOW: {fixes}\n"
    )


def help_text(
    verb: str | None = None, action: str | None = None, policy=None
) -> Built[str] | Refused:
    records = tuple(
        record for record in commands(policy) if verb is None or record.verb == verb
    )
    if not records:
        return refuse(
            f"InconsistentFacts: unknown verb {verb}",
            "No command grammar record names this verb.",
            "Use nwdes --help to choose a declared verb.",
        )
    if action is not None:
        records = tuple(record for record in records if record.action == action)
        if not records:
            return refuse(
                f"InconsistentFacts: unknown action {action}",
                f"No command grammar record names this action for {verb}.",
                f"Use nwdes {verb} --help to choose a declared action.",
            )
    if verb is None or (action is None and records[0].action is not None):
        return Built("".join(record.summary + "\n" for record in records))
    record = records[0]
    return Built(
        "\n".join(
            (
                record.summary,
                "Arguments:",
                *(f"{a.flag}  {a.meaning}" for a in record.arguments),
                "Refusals:",
                *(f"{name}  {condition}" for name, condition in record.refusals),
                *(f"Example: {example}" for example in record.earlier_examples),
                f"Example: {record.example}",
            )
        )
        + "\n"
    )


HOST_EXAMINATION_ACTIONS = ("approve",)
"""The examination actions the host runs and the examiner never does: the examiner's prompt does not list them, so the
examiner is not told how to grant itself a person's approval."""

_INSPECTION_FORMS = {
    "--workspace": "--workspace W",
    "PATH": "[PATH]",
    "NAME": "NAME",
    "-- ARGV": "-- ARGV",
}


def _examiner_commands():
    return tuple(
        command
        for command in EXAMINATION_COMMANDS
        if command.action not in HOST_EXAMINATION_ACTIONS
    )


def _inspection_signature(command):
    return " ".join(
        (
            "nwdes",
            command.verb,
            command.action,
            *(_INSPECTION_FORMS[argument.flag] for argument in command.arguments),
        )
    )


def commit_example(scope, role):
    """The bundle's commit form for a recording role: a record takes the type the shared table picks for run records."""
    return " ".join(
        (
            "nwdes commit",
            "--" + scope[0],
            shlex.quote(scope[1]),
            "--role",
            shlex.quote(role),
            "--type",
            commit_types.RECORD_TYPE.value,
            "--description",
            "Value",
        )
    )


def describe(kind, handoff=None, role=None, policy=None, subject=None):
    """Render role verbs and their worked examples from the table the CLI parses."""
    if kind == "craft" and role is not None and role not in drafts.CRAFT_ACTOR.members:
        raise ValueError("A craft reference requires one of its two crafter roles.")
    roles = {
        "product": "nw-product-owner --task discuss",
        "charter": "nw-product-owner --task charter",
        "design": "nw-solution-architect",
        "acceptance": "nw-acceptance-designer",
        "expectations": "nw-user-examiner --task expectations",
        "examine": "nw-user-examiner --task examine",
        "craft": "Crafters",
        "review": "Reviewers",
        "nw-solution-architect-reviewer": "nw-solution-architect-reviewer (design review of a changed shared decision or ADR; records with --subject design)",
        "nw-product-owner-reviewer": "nw-product-owner-reviewer (requirements review of the feature's product part; records with --subject requirements)",
    }
    scope = ("feature", "feature-id")

    def argument(field):
        if kind == "craft" and field.name == "role" and role is not None:
            return "--role " + role
        value = (
            " {" + ",".join(field.choices) + "}"
            if field.choices
            else ""
            if field.spec.kind == "boolean"
            else " "
            + {"text": "T", "line": "L", "command": "C", "integer": "N"}.get(
                field.spec.kind, "ID"
            )
        )
        text = (
            "--"
            + field.name
            + value
            + ("..." if field.repeated else "")
            + ("@" + field.alternative if field.alternative else "")
        )
        return text if field.required else "[" + text + "]"

    verbs = drafts.role_verbs(kind, policy)
    if not verbs:
        return ""
    roots = frozenset(drafts.ROOT_NAMES)
    fields = tuple(field for verb in verbs for field in verb.fields)
    field_kinds = frozenset(field.spec.kind for field in fields)
    names = frozenset(field.name for field in fields)
    additions = {verb.record: verb for verb in verbs if verb.action == "add"}

    def signature(verb):
        inherited = additions.get(verb.record) if verb.action == "set" else None
        shared = (
            frozenset(field.name for field in inherited.fields)
            if inherited
            else frozenset()
        )
        return (
            verb.name
            + " "
            + " ".join(
                argument(field)
                for field in verb.fields
                if field.name not in roots and field.name not in shared
            )
            + ("; fields as " + inherited.name if inherited else "")
        )

    legend = "; ".join(
        text
        for field_kind, text in (
            ("text", "T=text; --FIELD-file PATH reads literal UTF-8"),
            ("line", "L=line"),
            ("identity", "ID=lowercase id with digits and hyphens"),
            ("command", "C=single-line shlex command"),
            ("integer", "N=integer"),
        )
        if field_kind in field_kinds
    )
    inspection = (
        (
            "INSPECT (take --workspace only; not ROOTS):",
            *(_inspection_signature(command) for command in _examiner_commands()),
        )
        if kind == "examine"
        else ()
    )
    # A set or remove example repeats its add signature with --at; the signature line already states it.
    examples = (
        *(
            _role_example(kind, verb, scope, role, subject)
            for verb in verbs
            if verb.action not in ("set", "remove")
        ),
        *(command.example for command in _examiner_commands() if kind == "examine"),
    )
    return (
        "## ROLE VERBS\n"
        + roles.get(role, roles.get(kind, kind))
        + "\n"
        + "nwdes "
        + kind
        + " VERB ROOTS\nROOTS: "
        + " ".join(argument(field) for field in verbs[0].fields if field.name in roots)
        + "\nSCOPE: every recording verb needs --feature ID or --epic ID."
        + "\n"
        + legend
        + (
            "; --at/--model are 1-based"
            if "model" in names
            else "; --at is 1-based"
            if "at" in names
            else ""
        )
        + ("; ...=repeat" if any(field.repeated for field in fields) else "")
        + (
            "\n@X: only for alternative X; omit other alternatives' flags."
            if any(field.alternative for field in fields)
            else ""
        )
        + ("\nPLACE: exactly one of --shared or --in ID." if kind == "design" else "")
        + "\n"
        + "\n".join(map(signature, verbs))
        + "".join("\n" + line for line in inspection)
        + ("\n\n" + PRODUCT_VALUE_AUDIT if kind == "product" else "")
        + "\n\n## WORKED EXAMPLES\n"
        + "\n".join(examples)
    )


def is_bound():
    return "COMMANDS" in globals()
