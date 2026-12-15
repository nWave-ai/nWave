"""Helpers every verb family of the nwdes shell shares: refusal output, document ports, role inputs and the git and lock reads of a commit."""

import os
import sys
from contextlib import contextmanager
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path

from nwcore.adapters.file_lock import try_exclusive
from nwcore.adapters.git_blobs import head_blobs
from nwcore.adapters.git_query import git_output
from nwcore.adapters.receipt.file_receipt_store import FileReceiptStore
from nwcore.application.flow.publish import Published
from nwcore.cli.refusal import refusal_text
from nwcore.domain.documents.brand import Brand
from nwcore.domain.schema.unavailable_input import UnavailableInput
from nwcore.paths import machine_config
from nwcore.ports.lock_busy import LockBusy
from nwcore.ports.outputs_write_failed import OutputsWriteFailed
from nwcore.ports.outputs_written import OutputsWritten
from nwcore.ports.receipt_write_failed import ReceiptWriteFailed
from nwcore.record.freeze import freeze
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwdes import handoff
from nwdes.configuration import keys
from nwdes.destinations import CommitLocations, resolve
from nwdes.shell.asset_tree import decode_utf8, read_asset
from nwdes.shell.configuration_tiers import read_configuration_tier
from nwdes.shell.filesystem import check_paths, read_file, read_register, write_outputs
from nwdes.shell.ports import (
    AssetMissing,
    AssetUnreadable,
    BrandUnavailable,
    DocumentPorts,
    IOFailure,
    Missing,
    Unreadable,
)
from nwdes.shell.receipt_contract import receipt_path


def _refusal(defects):
    result = checked(None, defects)
    if isinstance(result, Refused):
        sys.stderr.write(
            "".join(
                refusal_text(
                    defect.what,
                    defect.why,
                    defect.how,
                    opt_out=defect.opt_out,
                    number=number,
                )
                for number, defect in enumerate(result.defects, 1)
            )
        )
        return 2
    return 0


def _read_named(path):
    raw = read_file(path)
    if isinstance(raw, bytes):
        try:
            raw.decode("utf-8")
        except UnicodeError as error:
            return Unreadable(path, str(error))
    return raw


def _inspection_failure(defects, unreadable=(), brand=None):
    input_defects = tuple(
        Defect(
            "InputUnreadable: " + raw.path,
            raw.reason
            if raw.path.startswith("git ")
            else f"The named file could not be read as UTF-8: {raw.reason}.",
            "Correct the cause in WHY, then rerun the same nwdes lane command."
            if raw.path.startswith("git ")
            else "Make the named file readable as UTF-8, then rerun the same nwdes command.",
        )
        for raw in unreadable
    )
    asset_defects = tuple(
        defect
        for failure in (brand.failures if isinstance(brand, BrandUnavailable) else ())
        for defect in (
            (
                Defect(
                    "AssetMissing: " + failure.path,
                    "The installed asset is absent: " + failure.reason + ".",
                    "Reinstall the nwave-ai package that supplies nwdes, "
                    "so the named asset is present.",
                ),
            )
            if isinstance(failure, AssetMissing)
            else failure.defects
        )
    )
    reported = frozenset(defect.what for defect in (*input_defects, *asset_defects))
    refusal = _refusal(
        (
            *input_defects,
            *asset_defects,
            *(defect for defect in defects if defect.what not in reported),
        )
    )
    return 1 if unreadable or isinstance(brand, BrandUnavailable) else refusal


def _named_failures(inputs, defects=()):
    missing = tuple(
        Defect(
            f"MissingFact: {flag} {path}",
            "The named input file does not exist.",
            f"Supply {flag} with the path of an existing handoff.",
        )
        for flag, path, raw in inputs
        if isinstance(raw, Missing)
    )
    unreadable = tuple(raw for _, _, raw in inputs if isinstance(raw, Unreadable))
    return _inspection_failure((*missing, *defects), unreadable)


def _installed_root():
    package_parent = Path(__file__).resolve().parents[2]
    return package_parent.parent if package_parent.name == "src" else package_parent


def _document_ports(args):
    root = _installed_root()
    global_config = args.global_config or str(
        machine_config.machine_config_path(Path.home())
    )
    return DocumentPorts(
        configuration=lambda tier, scope: read_configuration_tier(
            args.project_root,
            global_config,
            tier,
            scope,
            reads=args.configuration_reads,
        ),
        file=read_file,
        outputs=lambda outputs: write_outputs(args.repo_root, outputs),
        asset=lambda relative: read_asset(str(root), relative),
        register=lambda directory: read_register(args.repo_root, directory),
        confinement=lambda paths: check_paths(args.repo_root, paths),
        input=lambda: b"",
        asset_root=str(root),
    )


def _brand(ports: DocumentPorts) -> Built[Brand] | BrandUnavailable:
    root = Path(ports.asset_root)
    assets = []
    failures = []
    for name in ("nwave.css", "logo.svg"):
        relative = "nWave/data/brand/" + name
        value = ports.asset(relative)
        if isinstance(value, (AssetMissing, AssetUnreadable)):
            failures.append(value)
            continue
        decoded = decode_utf8(value, str(root / relative))
        if isinstance(decoded, AssetUnreadable):
            failures.append(decoded)
            continue
        assets.append((decoded.value, value))
    if failures:
        return BrandUnavailable(tuple(failures))
    return Built(Brand(assets[0][0], assets[1][1]))


def _emit(ports: DocumentPorts, outputs):
    confined = ports.confinement(tuple(output.path for output in outputs.outputs))
    if isinstance(confined, Refused):
        return _refusal(confined.defects)
    result = ports.outputs(outputs)
    if isinstance(result, IOFailure):
        _refusal(
            (
                Defect(
                    "OutputUnreadable: " + ", ".join(result.unwritten),
                    f"Writing these paths failed: {result.reason}.",
                    "Correct the filesystem condition reported in WHY (including "
                    "required read/write access, available space, or the named I/O "
                    "failure), then rerun the same nwdes command; outputs already "
                    "written print UNCHANGED.",
                ),
            )
        )
        return 1
    for status, path in result.paths:
        print(status, path)
    return 0


def _unavailable_input(flag, path, reason):
    return UnavailableInput(
        Defect(
            f"InputUnreadable: --{flag} {path}",
            reason,
            "Supply the named input as a readable UTF-8 file.",
        )
    )


def _read_handoff_diff(args):
    previous = None
    if args.handoff is not None:
        raw = _read_named(args.handoff)
        if isinstance(raw, bytes):
            previous = handoff.inspect_handoff(raw)
        elif isinstance(raw, Unreadable):
            failed = _unavailable_input("handoff", args.handoff, raw.reason)
            previous = handoff.HandoffInput(checked(None, (failed.defect,)), None)
    diff = None
    if args.diff is not None:
        raw = _read_named(args.diff)
        diff = (
            _unavailable_input("diff", args.diff, raw.reason)
            if isinstance(raw, Unreadable)
            else raw
            if isinstance(raw, bytes)
            else None
        )
    return previous, diff


def _declared_jev(tiers, kind):
    """The jev one tier declares; an absent or unknown tier declares nothing."""
    return _declared_entry(tiers, kind, keys.JEV)


def _declared_entry(tiers, kind, key):
    """The value one tier declares for a key; absent or unknown is none."""
    reading = dict(tiers).get(kind)
    if reading is None or reading.unknown:
        return None
    return reading.values.get(key)


def _declared_brief(tiers, kind):
    """The readable_brief object one tier declares, or None."""
    return _declared_entry(tiers, kind, keys.DOCUMENTS_READABLE_BRIEF)


def _handoff_scope(previous):
    """The scope the handoff names; a handoff that did not read names none."""
    result = previous.result if previous is not None else None
    return result.value.scope if isinstance(result, Built) else None


def _consent_tiers(args, previous):
    """Read every tier that may hold Jev consent, as (tier name, result) pairs.

    The repository tier lives at the project root, or at the repository root when no
    project root is named. The handoff's own feature or epic tier is read as well, so a
    scoped jev is refused there instead of being ignored.
    """
    global_config = args.global_config or str(
        machine_config.machine_config_path(Path.home())
    )
    root = args.project_root or args.repo_root
    scope = _handoff_scope(previous)
    named = [("global", None), ("repository", None)]
    if isinstance(scope, (handoff.Feature, handoff.Epic)):
        named.append((scope.kind.lower(), scope))
    tiers = tuple(
        (
            kind,
            read_configuration_tier(
                root, global_config, kind, scope, reads=args.configuration_reads
            ),
        )
        for kind, scope in named
    )
    defects = tuple(defect for _, reading in tiers for defect in reading.defects)
    return tiers, defects


def _examination_failure(result):
    _refusal(result.defects)
    return (
        1 if any(d.what.startswith("InputUnreadable:") for d in result.defects) else 2
    )


def repository_path(path: Path) -> str:
    """The recorded form of a repository path: forward slashes whatever separator the host writes."""
    return path.as_posix()


def _role_values(kind, verb, supplied):
    values = {name.replace("_", "-"): value for name, value in supplied.items()}
    defects = []
    for field in verb.fields:
        value = values.get(field.name)
        if value is None:
            continue
        if field.text:
            occurrences = value if field.repeated else (value,)
            decoded = []
            for item in occurrences:
                if (
                    isinstance(item, tuple)
                    and len(item) == 2
                    and isinstance(item[0], bool)
                ):
                    is_file, text = item
                    raw = _read_named(text) if is_file else None
                    if isinstance(raw, bytes):
                        text = raw.decode("utf-8")
                    elif raw is not None:
                        defects.append(
                            Defect(
                                "InputUnreadable: --" + field.name + "-file " + text,
                                raw.reason,
                                "Supply a readable strict UTF-8 file for this field.",
                            )
                        )
                    decoded.append(text)
                else:
                    decoded.append(item)
            values[field.name] = tuple(decoded) if field.repeated else decoded[0]
    return checked(freeze(values), defects)


def _resolve_destinations(args, ports):
    tiers = tuple(
        ports.configuration(tier, args.scope)
        for tier in ("global", "repository", args.scope.kind.lower())
    )
    return resolve(tiers, args.scope)


def _recorded_scope(scope, slice_id):
    """Scope a close records on its receipt: feature or epic, plus any slice."""
    return freeze(
        {
            **handoff.to_data(scope),
            **({"slice": slice_id} if slice_id is not None else {}),
        }
    )


def _review_git(root, arguments):
    from nwcore.git.environment import without_git_variables

    result = git_output(
        root,
        arguments,
        environment=without_git_variables(os.environ),
        how="Run from the candidate git checkout with git on PATH before recording or reviewing evidence.",
    )
    if isinstance(result, Refused):
        return result
    return Built(result.value.decode("utf-8", "surrogateescape"))


def _role_effect_failure(failure):
    _refusal(
        (
            Defect(
                "OutputUnreadable: " + ", ".join(failure.unwritten),
                failure.reason,
                "Restore filesystem access and retry the same role verb; the draft remains available.",
            ),
        )
    )
    return 1


def _commit_git(root, arguments):
    return git_output(
        root,
        arguments,
        environment=None,
        how="Run from the candidate Git checkout with git on PATH and correct the reported Git condition.",
    )


def _commit_failure(result):
    _refusal(result.defects)
    return (
        1
        if any(defect.what.startswith("InputUnreadable:") for defect in result.defects)
        else 2
    )


def _commit_locations(root):
    answer = _commit_git(root, ("rev-parse", "--git-path", "nwdes"))
    if isinstance(answer, Refused):
        return answer
    directory = answer.value.decode("utf-8", "surrogateescape").strip()
    return Built(CommitLocations(str((Path(root) / directory).resolve())))


@contextmanager
def _commit_lock(locations):
    with try_exclusive(locations.lock, mode=0o600) as attempt:
        if attempt is None:
            yield Built(locations)
        elif isinstance(attempt, LockBusy):
            yield checked(
                None,
                (
                    Defect(
                        "CommitInProgress: " + locations.lock,
                        "Another nwdes commit or authority close holds the lane's exclusive lock.",
                        "Let that invocation finish, then rerun this command; never remove a live OS lock.",
                    ),
                ),
            )
        else:
            yield checked(
                None,
                (
                    Defect(
                        "InputUnreadable: " + locations.lock,
                        attempt.reason,
                        "Restore access to the Git metadata directory, then rerun this command.",
                    ),
                ),
            )


def _head_blobs(root, head, paths):
    """The committed bytes of each path at head as (path, bytes or None) pairs; None is absent."""
    return head_blobs(partial(_commit_git, root), head, paths)


@dataclass(frozen=True)
class _RoleInputs:
    """The handoff and ADR register, read once per invocation."""

    handoff: object
    adr_directory: str
    register: object


def _read_inputs(ports, repo_root, destinations):
    return _RoleInputs(
        handoff=ports.file(str(Path(repo_root) / destinations.handoff)),
        adr_directory=destinations.adr_directory,
        register=ports.register(destinations.adr_directory),
    )


def _pinned_ports(ports, inputs):
    """Serve the ADR register from the invocation's read set."""

    def register(directory):
        if directory == inputs.adr_directory:
            return inputs.register
        return ports.register(directory)

    return replace(ports, register=register)


def _receipt_store(locations):
    return FileReceiptStore(partial(receipt_path, locations))


def _outputs_port(ports):
    """The shell's output write as the publication port: a failed write carries the same paths and reason."""

    def write(outputs):
        result = ports.outputs(outputs)
        if isinstance(result, IOFailure):
            return OutputsWriteFailed(result.unwritten, result.reason)
        return OutputsWritten(result)

    return write


def _published_result(outcome):
    if isinstance(outcome, Published):
        return outcome.value
    if isinstance(outcome, OutputsWriteFailed):
        return IOFailure(outcome.unwritten, outcome.reason)
    if isinstance(outcome, ReceiptWriteFailed):
        return IOFailure((outcome.location,), outcome.reason)
    return IOFailure((), outcome.reason)
