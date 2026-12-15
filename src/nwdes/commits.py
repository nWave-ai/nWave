"""Pure role ownership, leaf-path selection and conventional commit messages."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import TYPE_CHECKING

from nwcore.domain.documents.commit_types import RELEASE_TYPES, CommitType
from nwcore.domain.receipt.decode_receipt import decode_receipt
from nwcore.domain.receipt.generated_digests import generated_digests
from nwcore.domain.receipt.matches_disk import matches_disk
from nwcore.domain.receipt.receipt import Receipt
from nwcore.domain.receipt.receipt_malformed import ReceiptMalformed
from nwcore.domain.schema.unavailable_input import UnavailableInput
from nwcore.paths.local_path import local_path
from nwcore.record.empty import EMPTY
from nwcore.record.freeze import freeze
from nwcore.record.record import Record
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwcore.result.refusal import Refusal
from nwdes import drafts, prompt_recipes, prompts
from nwdes import handoff as model
from nwdes.commit_types import PathKind, picked_type
from nwdes.destinations import Destinations, DocumentKind


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.domain.documents.output_set import OutputSet
    from nwcore.domain.receipt.receipt_layout import ReceiptLayout


class Role(str, Enum):
    ProductOwner = "nw-product-owner"
    Architect = "nw-solution-architect"
    AcceptanceDesigner = "nw-acceptance-designer"
    Examiner = "nw-user-examiner"
    SoftwareCrafter = "nw-software-crafter"
    FunctionalCrafter = "nw-functional-software-crafter"
    CandidateReviewer = "nw-software-crafter-reviewer"
    OracleReviewer = "nw-acceptance-designer-reviewer"
    ArchitectReviewer = "nw-solution-architect-reviewer"
    ProductOwnerReviewer = "nw-product-owner-reviewer"


if frozenset(role.value for role in Role) != prompt_recipes.PROMPT_ROLES:
    raise RuntimeError(
        "WHAT: the Role enum and the recipe roles the flow pack registers differ. "
        "WHY: a recipe row may name only a role the pack registers, and a role the enum names must be a recipe role. "
        "HOW: make PROMPT_ROLES in src/nwdes/projection/layout.py and the Role enum name the same ten roles."
    )
CORRECTION = "ReleaseTypeCorrected"


_AUTHORITY_DOCUMENTS = MappingProxyType(
    {
        Role.ProductOwner: DocumentKind.Product,
        Role.Architect: DocumentKind.Architecture,
        Role.AcceptanceDesigner: DocumentKind.Acceptance,
        Role.Examiner: DocumentKind.Acceptance,
    }
)


_CRAFTERS = frozenset((Role.SoftwareCrafter, Role.FunctionalCrafter))


def _selected_slices(handoff, slice_id):
    slices = (handoff.design or EMPTY).get("slices", EMPTY)
    return tuple(
        (identity, value)
        for identity, value in slices.items()
        if slice_id is None or identity == slice_id
    )


def _designed_paths(selected):
    """The oracle and support paths of the given designed slices."""
    return frozenset(
        path
        for _, designed in selected
        for path in (designed.get("oracle"), *designed.get("supports", ()))
        if path is not None
    )


def _review_records(role, selected, directory):
    scopes = (
        drafts.review_scope(subject, identity)
        for recipe in prompt_recipes.recipes()
        if role.value in recipe.roles
        for subject in (recipe.review_subject, recipe.slice_review_subject)
        if subject is not None
        for identity in (
            (None,) if subject in drafts.FEATURE_SUBJECT_NAMES else selected
        )
    )
    return frozenset(
        directory + "/runs/" + drafts.DraftKey("review", scope.value).filename
        for scope in scopes
    )


def _cited_model_paths(handoff):
    """Every design model declaration's path, shared or per slice, of the handoff."""
    return frozenset(
        declaration["path"]
        for records in handoff.scoped_records()
        for declaration in records.get("models", ())
    )


def _architect_reserved(handoff, destinations):
    """The design model paths and the feature formal/ subtree: owned by the architect alone."""
    directory = destinations.handoff.rpartition("/")[0]
    return frozenset((*_cited_model_paths(handoff), directory + "/formal/"))


def owned_paths(
    role: Role,
    handoff: model.Handoff,
    destinations: Destinations,
    slice: str | None,
) -> frozenset[str]:
    """Project one role's ownership; a trailing slash denotes an owned subtree."""
    directory = destinations.handoff.rpartition("/")[0]
    selected = _selected_slices(handoff, slice)
    authority = _AUTHORITY_DOCUMENTS.get(role)
    briefs = dict(destinations.briefs)
    authority_paths = (
        frozenset(
            (
                destinations.handoff,
                briefs[authority],
                briefs[authority].removesuffix(".md") + ".html",
            )
        )
        if authority is not None
        else frozenset()
    )
    match role:
        case Role.ProductOwner | Role.Examiner:
            return authority_paths
        case Role.Architect:
            return authority_paths | {
                directory + "/design/",
                destinations.adr_directory.rstrip("/") + "/",
                *_architect_reserved(handoff, destinations),
            }
        case Role.AcceptanceDesigner:
            return authority_paths | _designed_paths(selected)
        case Role.SoftwareCrafter | Role.FunctionalCrafter:
            return frozenset(
                (
                    *(
                        target["path"]
                        for _, value in selected
                        for target in value.get("targets", ())
                    ),
                    *(
                        directory
                        + "/runs/"
                        + drafts.DraftKey("craft", identity).filename
                        for identity, _ in selected
                    ),
                )
            )
        case (
            Role.CandidateReviewer
            | Role.OracleReviewer
            | Role.ArchitectReviewer
            | Role.ProductOwnerReviewer
        ):
            return _review_records(
                role, tuple(identity for identity, _ in selected), directory
            )


def owns(owned: frozenset[str], path: str) -> bool:
    return local_path(path) and (
        path in owned
        or any(root.endswith("/") and path.startswith(root) for root in owned)
    )


def protected_paths(handoff, destinations, approved):
    """What a crafter may not commit: each designed oracle or support path the oracle review has not approved, and the whole feature directory, where a crafter's own run records stay its own."""
    directory = destinations.handoff.rpartition("/")[0]
    return frozenset(
        (
            directory + "/",
            *(_designed_paths(_selected_slices(handoff, None)) - approved),
        )
    )


def _protected(path, permission):
    return owns(permission.protected, path) and not owns(permission.owned, path)


def _may_commit(permission, path):
    """Whether the default selection takes this path: a crafter any unprotected lane file, any other role its owned paths."""
    if permission.role in _CRAFTERS:
        return local_path(path) and not _protected(path, permission)
    return owns(permission.owned, path)


def path_owners(handoff, destinations, paths) -> Mapping[str, frozenset[Role]]:
    """Project the complete ownership relation, never an inferred writer."""
    permissions = tuple(
        (role, owned_paths(role, handoff, destinations, None)) for role in Role
    )
    return MappingProxyType(
        {
            path: frozenset(role for role, owned in permissions if owns(owned, path))
            for path in paths
        }
    )


_TEST_DIRECTORIES = frozenset(("test", "tests"))


def _is_test_file(path):
    """A test by its place or its name: a test directory on the path, or a file named test_<x> or <x>_test."""
    *directories, name = path.split("/")
    stem = name.rsplit(".", 1)[0]
    return (
        any(directory in _TEST_DIRECTORIES for directory in directories)
        or stem.startswith("test_")
        or stem.endswith("_test")
    )


def path_kinds(handoff, destinations, paths):
    """Classify each selected path: a record, a rendered document, a test (designed, or named as one), or product code."""
    directory = destinations.handoff.rpartition("/")[0]
    documents = frozenset(
        path
        for _, brief in destinations.briefs
        for path in (brief, brief.removesuffix(".md") + ".html")
    )
    designed = _designed_paths(_selected_slices(handoff, None))
    adr_prefix = destinations.adr_directory.rstrip("/") + "/"

    def kind(path):
        if path == destinations.handoff or path.startswith(directory + "/runs/"):
            return PathKind.Record
        if path in documents or path.startswith(adr_prefix):
            return PathKind.Document
        if path in designed or _is_test_file(path):
            return PathKind.Test
        return PathKind.Code

    return MappingProxyType({path: kind(path) for path in paths})


@dataclass(frozen=True)
class _SelectionRefused(Refused):
    """Retain unadmitted names for independent receipt diagnostics, never effects."""

    candidate_paths: tuple[str, ...]


def _unowned(path):
    return Defect(
        f"UnownedFile: {path}",
        f"No delivery role owns {path}.",
        "Name only paths a delivery role owns; nwdes never stages an unowned file.",
    )


@dataclass(frozen=True)
class Permission:
    """One role's commit permission for a selection: its owned paths, who owns each path, and the paths a crafter may not commit."""

    role: Role
    owned: frozenset[str]
    owners: Mapping[str, frozenset[Role]]
    protected: frozenset[str]
    cited: frozenset[str] = frozenset()


def _owned_elsewhere(path, permission):
    """The refusal for a design model or formal file the architect owns, naming that owner."""
    return Defect(
        f"UnownedFile: {path}",
        f"{path} is a design model or formal file owned by {Role.Architect.value}, "
        f"not {permission.role.value}.",
        f"Ask {Role.Architect.value} to commit it, or name only paths this role owns.",
    )


def _path_defect(permission, path):
    """The refusal a named path earns from this role, or None when the role may commit it."""
    if permission.role in _CRAFTERS:
        if owns(permission.cited, path) and not owns(permission.owned, path):
            return Defect(
                f"ProtectedFile: {path}",
                f"{path} is a design model or formal file owned by {Role.Architect.value}, "
                "not a crafter.",
                f"Ask {Role.Architect.value} to commit it; commit the implementation without this path.",
            )
        if not local_path(path):
            return _unowned(path)
        if _protected(path, permission):
            return Defect(
                f"ProtectedFile: {path}",
                f"{path} is an oracle, support or feature record a crafter may not commit; "
                "an oracle or support file is committable only once the oracle review approved its bytes.",
                "Commit the implementation without this path; a feature record is changed by its own role.",
            )
        return None
    if owns(permission.owned, path):
        return None
    if owns(permission.cited, path):
        return _owned_elsewhere(path, permission)
    return None if permission.owners.get(path) else _unowned(path)


def select_paths(permission, changed, explicit):
    paths = (
        tuple(dict.fromkeys(explicit))
        if explicit
        else tuple(sorted(path for path in changed if _may_commit(permission, path)))
    )
    problems = tuple(
        defect
        for defect in (_path_defect(permission, path) for path in paths)
        if defect is not None
    )
    empty = (
        (
            Defect(
                f"NothingToCommit: {permission.role.value}",
                "No changed owned file was selected.",
                "Close this role's work and select its changed owned files with nwdes commit.",
            ),
        )
        if not paths
        else ()
    )
    result = checked(paths, (*problems, *empty))
    return (
        _SelectionRefused(result.refusal, paths)
        if isinstance(result, Refused)
        else result
    )


@dataclass(frozen=True)
class TypeChoice:
    """The type a commit lands with, and the release type the caller named that nwdes corrected."""

    kind: CommitType
    corrected_from: CommitType | None = None


def _type_missing() -> Defect:
    return Defect(
        "MissingFact: --type",
        "A commit that stages product code or tests names no default type: nwdes picks a type only for a commit of run records or rendered documents.",
        "Rerun the same nwdes commit with --type set to one of: "
        + ", ".join(kind.value for kind in CommitType)
        + ".",
    )


def choose_type(
    kinds: frozenset[PathKind], requested: CommitType | None
) -> Built[TypeChoice] | Refused:
    """The type a commit lands with, decided from its path kinds and the requested type alone."""
    picked = picked_type(kinds)
    if picked is None:
        return (
            Built(TypeChoice(requested))
            if requested is not None
            else Refused(Refusal(_type_missing()))
        )
    if requested is None:
        return Built(TypeChoice(picked))
    if requested in RELEASE_TYPES:
        return Built(TypeChoice(picked, requested))
    return Built(TypeChoice(requested))


def correction_notice(asked: CommitType, used: CommitType, command: str) -> str:
    """The stderr notice of a corrected release type: WHAT names both types, WHY and HOW carry the complete next command."""
    return (
        f"WHAT: {CORRECTION}: {asked.value} to {used.value}. The commit landed as {used.value}.\n"
        f"WHY: a commit of only run records or rendered documents is not a {asked.value} change; with {asked.value} a repository that derives its version from conventional commits would cut a release for bookkeeping and list it as a change.\n"
        f"HOW: omit --type for such a commit, or pass --type {used.value}; the complete command: {command}\n"
    )


@dataclass(frozen=True)
class ReceiptUnavailable:
    role: Role
    defect: Defect

    @property
    def subject(self) -> str:
        return self.role.value


def close_receipt(role: Role, scope, head, published: OutputSet) -> Receipt:
    return Receipt(role.value, freeze(scope), head, generated_digests(published))


def read_receipt(layout: ReceiptLayout, raw: bytes, path: str):
    parsed = decode_receipt(layout, raw)
    if isinstance(parsed, ReceiptMalformed):
        return checked(
            None,
            (
                Defect(
                    "InputUnreadable: " + path,
                    "The close receipt cannot be read: " + parsed.reason,
                    "Restore the role's published close receipt before nwdes commit.",
                ),
            ),
        )
    return Built(parsed)


def recording_role(kind, subject=None, actor=None):
    if kind == "craft":
        if actor is None:
            return checked(
                None,
                (
                    Defect(
                        "MissingFact: --role",
                        "The close receipt names the crafter that actually closed.",
                        "Rerun craft close with --role "
                        + " or --role ".join(drafts.CRAFT_ACTOR.members)
                        + ".",
                    ),
                ),
            )
        if actor not in drafts.CRAFT_ACTOR.members:
            return checked(
                None,
                (
                    Defect(
                        "PartInvalid: --role",
                        "A craft close must name one of its two crafter roles.",
                        "Use --role "
                        + " or --role ".join(drafts.CRAFT_ACTOR.members)
                        + ".",
                    ),
                ),
            )
        return Built(Role(actor))
    return Built(
        Role(
            next(
                role
                for recipe in prompt_recipes.recipes()
                if prompts.recording_kind(recipe) == kind
                and (
                    kind != "review"
                    or subject in (recipe.review_subject, recipe.slice_review_subject)
                )
                for role in recipe.roles
            )
        )
    )


def _scope_flags(scope):
    kind = scope.get("kind", "").lower()
    return f" --{kind} {scope['id']}" if kind in ("feature", "epic") else ""


def _close_command(role, scope, slice_id):
    recipe = next(
        recipe for recipe in prompt_recipes.recipes() if role.value in recipe.roles
    )
    kind = prompts.recording_kind(recipe)
    subject = (
        recipe.slice_review_subject
        if slice_id is not None and recipe.slice_review_subject is not None
        else recipe.review_subject
    )
    return (
        "nwdes "
        + kind
        + " close"
        + (f" --subject {subject}" if subject else "")
        + _scope_flags(scope)
        + (f" --slice {slice_id}" if slice_id else "")
        + (f" --role {role.value}" if kind == "craft" else "")
    )


def authority_kind(kind):
    return any(
        prompts.recording_kind(recipe) == kind
        and any(Role(role) in _AUTHORITY_DOCUMENTS for role in recipe.roles)
        for recipe in prompt_recipes.recipes()
    )


def is_own_matching_receipt(receipt, role, scope, current) -> bool:
    """This role's close for this recorded scope, still matching the disk."""
    return (
        isinstance(receipt, Receipt)
        and receipt.subject == role.value
        and receipt.scope == scope
        and matches_disk(receipt, current)
    )


@dataclass(frozen=True)
class CommitRequest:
    role: Role
    slice: str | None
    explicit: tuple[str, ...]


@dataclass(frozen=True)
class CommitObservation:
    head: str
    staged: tuple[str, ...]
    changed: frozenset[str]
    receipts: tuple[Receipt | ReceiptUnavailable, ...]
    current: Record
    directories: frozenset[str]
    approved: frozenset[str]


def _receipt_problems(request, scope, receipt, observed):
    role, slice_id = request.role, request.slice
    if isinstance(receipt, ReceiptUnavailable):
        return ()
    if receipt is None:
        return (
            Defect(
                "MissingCloseReceipt: "
                + role.value
                + _scope_flags(scope)
                + (f" --slice {slice_id}" if slice_id else ""),
                "No close receipt exists for this role and scope.\n"
                "StaleBase not run: no close receipt exists.",
                "Close your draft first with "
                + _close_command(role, scope, slice_id)
                + ".",
            ),
        )
    stale = (
        (
            Defect(
                "StaleBase: " + role.value,
                f"The role closed at {receipt.anchor}; lane HEAD is {observed.head}.",
                "Reconcile the intervening commit and close this role's draft again before nwdes commit.",
            ),
        )
        if receipt.anchor != observed.head
        else ()
    )
    return stale


def prepare_commit(request: CommitRequest, document, destinations, observed):
    role, slice_id, explicit = request.role, request.slice, request.explicit
    owned = owned_paths(role, document, destinations, slice_id)
    protected = protected_paths(document, destinations, observed.approved)
    permission = Permission(
        role,
        owned,
        path_owners(document, destinations, (*observed.changed, *explicit)),
        protected,
        _architect_reserved(document, destinations),
    )
    selected = select_paths(permission, observed.changed, explicit)
    paths = (
        selected.candidate_paths
        if isinstance(selected, _SelectionRefused)
        else selected.value
    )
    scope = freeze(model.to_data(document.scope))
    receipt = next(
        (
            receipt
            for receipt in observed.receipts
            if receipt.subject == role.value
            and (
                isinstance(receipt, ReceiptUnavailable)
                or (
                    Record(
                        (name, value)
                        for name, value in receipt.scope.items()
                        if name != "slice"
                    )
                    == scope
                    and (slice_id is None or receipt.scope.get("slice") == slice_id)
                )
            )
        ),
        None,
    )
    index = (
        (
            Defect(
                "IndexNotClean: " + ", ".join(observed.staged),
                "The index already holds staged paths.",
                "Run git restore --staged -- "
                + " ".join(observed.staged)
                + " without discarding their working-tree changes, then rerun nwdes commit.",
            ),
        )
        if observed.staged
        else ()
    )
    directories = tuple(
        Defect(
            "UnownedFile: " + path,
            "A directory is not an owned leaf path that nwdes can stage exactly.",
            "Name each owned file separately with --path; nwdes never stages a directory.",
        )
        for path in paths
        if path in observed.directories
    )
    problems = (
        *index,
        *(
            receipt.defect
            for receipt in observed.receipts
            if isinstance(receipt, ReceiptUnavailable)
        ),
        *(
            value.defect
            for value in observed.current.values()
            if isinstance(value, UnavailableInput)
        ),
        *_receipt_problems(request, scope, receipt, observed),
        *(
            defect
            for defect in (selected.defects if isinstance(selected, Refused) else ())
            if not (
                defect.what == f"NothingToCommit: {role.value}"
                and not any(_may_commit(permission, path) for path in observed.changed)
                and isinstance(receipt, Receipt)
                and all(
                    observed.current.get(path) == value
                    for path, value in receipt.entries.items()
                )
            )
        ),
        *directories,
    )
    return checked(
        paths
        if any(path in observed.changed for path in paths)
        or any(_may_commit(permission, path) for path in observed.changed)
        else (),
        problems,
    )
