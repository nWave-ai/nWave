"""The commit verb of the nwdes shell, with the close receipts it reads and publishes, and the examine limits and reports of a close."""

import json
import os
import shlex
import sys
from dataclasses import dataclass
from pathlib import Path

from nwcore.adapters.git_query import in_worktree
from nwcore.application.flow.publish import publish_outputs_and_receipt
from nwcore.domain.documents.commit_message import commit_message
from nwcore.domain.documents.commit_types import CommitType
from nwcore.domain.journal.journal_digest import digest_or_none
from nwcore.domain.receipt.receipt import Receipt
from nwcore.domain.receipt.receipt_is_pending import receipt_is_pending
from nwcore.domain.schema.unavailable_input import UnavailableInput
from nwcore.record.empty import EMPTY
from nwcore.record.record import Record
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwdes import commits, handoff
from nwdes.destinations import resolve
from nwdes.shell import probe
from nwdes.shell.approval_gate import _approved_oracle_paths
from nwdes.shell.document_store import read_document_or_raise
from nwdes.shell.document_verb import _acceptance_context
from nwdes.shell.filesystem import read_file
from nwdes.shell.git import _status_entries
from nwdes.shell.ports import Missing, Unreadable
from nwdes.shell.receipt_contract import receipt_contract, receipt_path
from nwdes.shell.verb_support import (
    _commit_failure,
    _commit_git,
    _commit_locations,
    _commit_lock,
    _document_ports,
    _head_blobs,
    _outputs_port,
    _published_result,
    _receipt_store,
)


def _examine_limits(args, destinations):
    """The examine limit and the level name in effect for the scope; None, None outside a git worktree."""
    context = _acceptance_context(args, destinations)
    if isinstance(context, Refused) or context.value is None:
        return None, None
    return context.value[2], context.value[3]


def _published_decision(path):
    """The outcome of the examination published at `path`, and whether it counts a round; a publication without verdicts is rejected and counts."""
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    published = document.get("examination")
    if not published:
        return "rejected", True
    return handoff.examination_decision(
        published, (), document.get("expectations"), document.get("outside")
    )


def _stale_candidate(recorded, head):
    return Defect(
        "StaleCandidate: examine prompt",
        f"the examine prompt was built on commit {recorded}, but HEAD is now {head}; "
        "the examination's evidence holds only for the commit the examiner saw.",
        "Rebuild the examine prompt on the current commit with nwdes prompt --role "
        "nw-user-examiner --task examine, then record the examination again.",
    )


def _read_close_receipts(locations):
    receipts = []
    for role in commits.Role:
        path = receipt_path(locations, role.value)
        raw = read_file(path)
        if isinstance(raw, Missing):
            continue
        if isinstance(raw, Unreadable):
            receipts.append(
                commits.ReceiptUnavailable(
                    role,
                    Defect(
                        "InputUnreadable: " + path,
                        raw.reason,
                        "Restore read access to the role's close receipt.",
                    ),
                )
            )
            continue
        parsed = commits.read_receipt(receipt_contract().layout, raw, path)
        receipts.append(
            commits.ReceiptUnavailable(role, parsed.defects[0])
            if isinstance(parsed, Refused)
            else parsed.value
        )
    return tuple(receipts)


def _current_digests(root, paths):
    values = []
    for relative in paths:
        path = Path(root) / relative
        try:
            raw = (
                os.readlink(os.fsencode(path))  # noqa: PTH115 - Path.readlink normalizes raw target bytes.
                if path.is_symlink()
                else path.read_bytes()
            )
            value = digest_or_none(raw)
        except FileNotFoundError:
            value = None
        except OSError as error:
            value = UnavailableInput(
                Defect(
                    "InputUnreadable: " + relative,
                    str(error),
                    "Restore access to the named file before closing or committing.",
                )
            )
        values.append((relative, value))
    return Record(values)


def _receipt_digests(root, receipts, handoff_path, handoff_read):
    """Digest each covered path once; the handoff uses the bytes already read."""
    covered = dict.fromkeys(
        path
        for receipt in receipts
        if isinstance(receipt, Receipt)
        for path in receipt.entries
    )
    digests = _current_digests(
        root, tuple(path for path in covered if path != handoff_path)
    )
    if handoff_path not in covered:
        return digests
    return Record(
        (*digests.items(), (handoff_path, _read_digest(handoff_path, handoff_read)))
    )


def _read_digest(relative, read):
    if isinstance(read, Missing):
        return None
    if isinstance(read, Unreadable):
        return UnavailableInput(
            Defect(
                "InputUnreadable: " + relative,
                read.reason,
                "Restore access to the named file before closing or committing.",
            )
        )
    return digest_or_none(read)


def _head_digests(root, head, paths):
    if not paths:
        return Built(EMPTY)
    blobs = _head_blobs(root, head, paths)
    if isinstance(blobs, Refused):
        return blobs
    return Built(
        Record(
            (path, None if data is None else digest_or_none(data))
            for path, data in blobs.value
        )
    )


@dataclass(frozen=True)
class _ReceiptSnapshot:
    head: str
    receipts: tuple[Receipt | commits.ReceiptUnavailable, ...]
    current: Record


def _active_close_receipts(root, locations, snapshot, retain_role=None):
    paths = tuple(
        dict.fromkeys(
            path
            for receipt in snapshot.receipts
            if isinstance(receipt, Receipt)
            for path in receipt.entries
        )
    )
    at_head = _head_digests(root, snapshot.head, paths)
    if isinstance(at_head, Refused):
        return at_head
    active = []
    for receipt in snapshot.receipts:
        if (
            isinstance(receipt, commits.ReceiptUnavailable)
            or (retain_role is not None and receipt.subject == retain_role.value)
            or any(
                isinstance(snapshot.current.get(path), UnavailableInput)
                for path in receipt.entries
            )
            or receipt_is_pending(receipt, snapshot.current, at_head.value)
        ):
            active.append(receipt)
            continue
        try:
            Path(receipt_path(locations, receipt.subject)).unlink()
        except OSError as error:
            return checked(
                None,
                (
                    Defect(
                        "InputUnreadable: " + receipt_path(locations, receipt.subject),
                        str(error),
                        "Restore access to the obsolete close receipt, then rerun.",
                    ),
                ),
            )
    return Built(tuple(active))


def _commit_context(args):
    args.product = False
    args.invocation = handoff.invocation(
        "document",
        None,
        vars(args),
        project_root_is_directory=Path(args.project_root).is_dir(),
    )
    if args.invocation.defects:
        return checked(None, args.invocation.defects)
    args.scope = args.invocation.scope.value
    ports = _document_ports(args)
    tiers = tuple(
        ports.configuration(tier, args.scope)
        for tier in ("global", "repository", args.scope.kind.lower())
    )
    resolved = resolve(tiers, args.scope)
    if isinstance(resolved, Refused):
        return resolved
    path = str(Path(args.repo_root) / resolved.value.handoff)
    raw = ports.file(path)
    if isinstance(raw, Missing):
        return checked(
            None,
            (
                Defect(
                    "MissingFact: " + path,
                    "The requested delivery has no published handoff.",
                    "Close the role's draft in this checkout before nwdes commit.",
                ),
            ),
        )
    if isinstance(raw, Unreadable):
        return checked(
            None,
            (
                Defect(
                    "InputUnreadable: " + path,
                    raw.reason,
                    "Restore read access to the published handoff before nwdes commit.",
                ),
            ),
        )
    inspected = handoff.inspect_handoff(raw)
    parsed = inspected.result
    return (
        parsed
        if isinstance(parsed, Refused)
        else Built((parsed.value, resolved.value, inspected))
    )


def _commit_observation(args, document, destinations, locations, inspected):
    head = _commit_git(args.repo_root, ("rev-parse", "--verify", "HEAD^{commit}"))
    status = _commit_git(
        args.repo_root,
        ("status", "--porcelain", "-z", "--untracked-files=all", "--no-renames"),
    )
    failures = tuple(
        defect
        for result in (head, status)
        if isinstance(result, Refused)
        for defect in result.defects
    )
    if failures:
        return checked(None, failures)
    entries = _status_entries(status.value.decode("utf-8", "surrogateescape"))
    changed = frozenset(path for code, path in entries if code != "!!")
    approved = _approved_oracle_paths(
        args.repo_root,
        destinations.handoff.rpartition("/")[0],
        _document_ports(args),
        inspected,
    )
    protected = commits.protected_paths(document, destinations, approved)
    owned = commits.owned_paths(
        commits.Role(args.role), document, destinations, args.slice
    )
    permission = commits.Permission(
        commits.Role(args.role),
        owned,
        commits.path_owners(document, destinations, (*changed, *args.path)),
        protected,
    )
    selection = commits.select_paths(permission, changed, tuple(args.path))
    selected = (
        selection.candidate_paths if isinstance(selection, Refused) else selection.value
    )
    receipts = _read_close_receipts(locations)
    paths = tuple(
        dict.fromkeys(
            path
            for receipt in receipts
            if isinstance(receipt, Receipt)
            for path in receipt.entries
        )
    )
    current = _current_digests(args.repo_root, paths)
    revision = head.value.decode("ascii").strip()
    active = _active_close_receipts(
        args.repo_root,
        locations,
        _ReceiptSnapshot(revision, receipts, current),
        retain_role=commits.Role(args.role),
    )
    if isinstance(active, Refused):
        return active
    return Built(
        commits.CommitObservation(
            revision,
            tuple(path for code, path in entries if code[0] not in (" ", "?", "!")),
            changed,
            active.value,
            current,
            frozenset(
                path
                for path in selected
                if (Path(args.repo_root) / path).is_dir()
                and not (Path(args.repo_root) / path).is_symlink()
            ),
            approved,
        )
    )


def _commit_rejected(root, paths, rejected):
    staged = _commit_git(
        root,
        ("--literal-pathspecs", "diff", "--cached", "--name-only", "-z", "--", *paths),
    )
    rollback = None
    if isinstance(staged, Built):
        names = tuple(
            path.decode("utf-8", "surrogateescape")
            for path in staged.value.split(b"\0")
            if path
        )
        if names:
            rollback = _commit_git(
                root, ("--literal-pathspecs", "restore", "--staged", "--", *names)
            )
    from nwcore.git.failure import failure_text

    problems = (
        Defect(
            "CommitRejected: role commit",
            failure_text(rejected),
            "Correct the Git or hook rejection and rerun nwdes commit; hooks stay enabled.",
        ),
        *(staged.defects if isinstance(staged, Refused) else ()),
        *(rollback.defects if isinstance(rollback, Refused) else ()),
    )
    return _commit_failure(checked(None, problems))


def _commit_command(args, kind):
    """The complete nwdes commit command this call made, with the type the commit lands with."""
    words = ["nwdes", "commit", "--repo-root", args.repo_root]
    words += ["--project-root", args.project_root] if args.project_root else []
    words += ["--global-config", args.global_config] if args.global_config else []
    words += ["--feature", args.feature] if args.feature else []
    words += ["--epic", args.epic] if args.epic else []
    words += ["--slice", args.slice] if args.slice else []
    words += ["--role", args.role]
    words += [word for path in args.path for word in ("--path", path)]
    words += ["--type", kind.value, "--description", args.description]
    words += ["--scope", args.message_scope] if args.message_scope else []
    words += ["--body", args.body] if args.body else []
    return " ".join(shlex.quote(word) for word in words)


def _commit(args):
    located = _commit_locations(args.repo_root)
    if isinstance(located, Refused):
        return _commit_failure(located)
    with _commit_lock(located.value) as locked:
        if isinstance(locked, Refused):
            return _commit_failure(locked)
        context = _commit_context(args)
        if isinstance(context, Refused):
            return _commit_failure(context)
        document, destinations, inspected = context.value
        observed = _commit_observation(
            args, document, destinations, located.value, inspected
        )
        if isinstance(observed, Refused):
            return _commit_failure(observed)
        admitted = commits.prepare_commit(
            commits.CommitRequest(
                commits.Role(args.role), args.slice, tuple(args.path)
            ),
            document,
            destinations,
            observed.value,
        )
        if isinstance(admitted, Refused):
            return _commit_failure(admitted)
        paths = admitted.value
        if not paths:
            try:
                Path(receipt_path(located.value, args.role)).unlink()
            except OSError as error:
                return _commit_failure(
                    checked(
                        None,
                        (
                            Defect(
                                "InputUnreadable: "
                                + receipt_path(located.value, args.role),
                                str(error),
                                "Restore access to remove the unchanged close receipt, then rerun nwdes commit.",
                            ),
                        ),
                    )
                )
            print("NOOP", observed.value.head)
            return 0
        choice = commits.choose_type(
            frozenset(commits.path_kinds(document, destinations, paths).values()),
            None if args.type is None else CommitType(args.type),
        )
        if isinstance(choice, Refused):
            return _commit_failure(choice)
        present, deleted = [], []
        for path in paths:
            (
                present if os.path.lexists(Path(args.repo_root) / path) else deleted
            ).append(path)
        from nwcore.git.git_run import GitNotRun
        from nwcore.git.invoke import invoke

        for arguments in (
            ("--literal-pathspecs", "add", "--", *present) if present else (),
            ("--literal-pathspecs", "rm", "--cached", "--quiet", "--", *deleted)
            if deleted
            else (),
        ):
            if not arguments:
                continue
            staged = invoke(args.repo_root, arguments, environment=None)
            if isinstance(staged, GitNotRun) or staged.code:
                return _commit_rejected(args.repo_root, paths, staged)
        message = commit_message(
            choice.value.kind,
            args.description,
            args.message_scope,
            args.body,
        )
        committed = invoke(
            args.repo_root,
            (
                "commit",
                "--only",
                "-m",
                message,
                "--",
                *(f":(literal){path}" for path in paths),
            ),
            environment=None,
        )
        if isinstance(committed, GitNotRun) or committed.code:
            return _commit_rejected(args.repo_root, paths, committed)
        revision = _commit_git(
            args.repo_root, ("rev-parse", "--verify", "HEAD^{commit}")
        )
        if isinstance(revision, Refused):
            return _commit_failure(revision)
        if choice.value.corrected_from is not None:
            print(
                commits.correction_notice(
                    choice.value.corrected_from,
                    choice.value.kind,
                    _commit_command(args, choice.value.kind),
                ),
                file=sys.stderr,
                end="",
            )
        try:
            Path(receipt_path(located.value, args.role)).unlink()
        except OSError as error:
            return _commit_failure(
                checked(
                    None,
                    (
                        Defect(
                            "InputUnreadable: "
                            + receipt_path(located.value, args.role),
                            str(error),
                            "The Git commit landed; restore access to remove its consumed close receipt before another role closes.",
                        ),
                    ),
                )
            )
        print("COMMITTED", revision.value.decode("ascii").strip())
        for path in paths:
            print(path)
        return 0


def _reported_close(kind, values, context, result):
    """Print the uncarried-decision warnings after an accepted design close; never refuses."""
    if result == 0 and kind == "design" and values["outcome"] == "accepted":
        _report_uncarried_decisions(
            _read_handoff_bytes,
            context.args.repo_root,
            context.destinations.handoff,
        )
    return result


def _read_handoff_bytes(path):
    """The handoff's bytes; a missing or unreadable file raises the operating system's own error, as before the read was injected."""
    return read_document_or_raise(Path(path))


def _report_uncarried_decisions(read, root, handoff_path):
    """Name each Confirmed product decision the closed design does not carry; never refuses.

    The handoff is read by the reader the caller injects, which raises the operating system's own error for a file it cannot
    read; the shell lets that error escape, as it always did.
    """
    stored = json.loads(read(str(Path(root) / handoff_path)).decode("utf-8"))
    for text in handoff.uncarried_confirmed_decisions(stored):
        print(
            "WARNING WHAT: the design does not carry the confirmed product decision "
            + repr(text)
            + " as a shared constraint."
            + "\nWHY: the design closed, so the decision may have been replaced without a recorded owner release."
            + "\nHOW: run, in order, nwdes design open --from-current; nwdes design constraint add --shared --text "
            + shlex.quote(text)
            + "; nwdes design close --outcome accepted --diagnostic 'Carries the confirmed product decision.' Or record why the product owner released it.",
            file=sys.stdout,
        )


def _retire_workspaces(root, locations, handoff):
    """Remove the examination workspace this scope's prompt recorded, after publication."""
    outcomes = probe.retire(root, locations.workspaces, handoff)
    if not outcomes:
        print(
            "WARNING WHAT: no examination workspace is recorded for this scope in "
            + locations.workspaces
            + ".\nWHY: a workspace is removed only by a close run from the worktree whose "
            "prompt recorded it; this close found none here and removes nothing.\n"
            "HOW: run nwdes examine close from the worktree that built the examine prompt.",
            file=sys.stderr,
        )
    _report_workspaces(outcomes)


def _report_workspaces(outcomes):
    for outcome, path, reason in outcomes:
        if outcome == "removed":
            print("REMOVED", path)
        elif outcome == "gone":
            print("ABSENT", path, "- already removed; its record is dropped")
        else:
            print("KEPT", path, "-", reason)


def _discard_workspace(args, destinations):
    """Remove the workspace an aborted examination recorded; nothing is published by an abort."""
    if not in_worktree(args.repo_root, os.environ):
        return None
    locations = _commit_locations(args.repo_root)
    if isinstance(locations, Refused):
        return _commit_failure(locations)
    handoff = str(Path(args.repo_root) / destinations.handoff)
    _report_workspaces(probe.discard(locations.value.workspaces, handoff))
    return None


def _publish_role_close(ports, outputs, session, scope):
    outcome = publish_outputs_and_receipt(
        _outputs_port(ports),
        _receipt_store(session.locations),
        receipt_contract().layout,
        outputs,
        lambda written: commits.close_receipt(
            session.role, scope, session.head, written
        ),
    )
    return _published_result(outcome)
