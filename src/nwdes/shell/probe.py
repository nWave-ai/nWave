"""Filesystem and process effects for public examination workspaces."""

import errno
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from nwcore.adapters.bounded_process import run_bounded
from nwcore.adapters.bounded_start import BoundedStart
from nwcore.adapters.declared_executable import (
    declared_status,
    open_declared,
    open_declared_windows,
    windows_unchanged,
)
from nwcore.adapters.name_status import OsNameStatus
from nwcore.adapters.probe_output import pass_through_output
from nwcore.adapters.process_timed_out import ProcessTimedOut
from nwcore.adapters.workspace_listing import enumerate_entries, real_path
from nwcore.examine import examine_rounds
from nwcore.examine.examine_rounds_record import ExamineRoundsRecord
from nwcore.examine.workspace.examination_workspace import ExaminationWorkspace
from nwcore.examine.workspace.probe_runtime import ProbeRuntime
from nwcore.examine.workspace.projection import required_paths
from nwcore.examine.workspace.workspace_records import (
    discard_refusal,
    record_glob,
    record_name,
    scope_key,
)
from nwcore.git.projection_read import git_for_projection
from nwcore.paths.file_identity import file_identity, same_file
from nwcore.paths.path_flavour import host_flavour, on_windows
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwdes import packets, prose
from nwdes.configuration import examine_workspace
from nwdes.configuration.locations import LOCATIONS
from nwdes.shell import suite_run
from nwdes.shell.document_store import store_document
from nwdes.shell.examined_workspace import ExaminedWorkspace


WORKSPACE_PREFIX = LOCATIONS.segment("examine.scratch")

_NAME_STATUS = OsNameStatus()


def _committed(root, name):
    """The committed blob at HEAD for one path, or None when HEAD does not commit it."""
    listed = git_for_projection(root, ("ls-tree", "-z", "HEAD", "--", name))
    if isinstance(listed, Refused):
        return listed
    if not listed.value:
        return Built(None)
    found = git_for_projection(root, ("cat-file", "blob", "HEAD:" + name))
    if isinstance(found, Refused) and name == examine_workspace.DECLARATION_FILE:
        return checked(None, (examine_workspace.declaration_unreadable(),))
    return found


def _working_tree(root, name):
    """The bytes of one working-tree file, or None when it is absent or cannot be read."""
    try:
        return (Path(root) / name).read_bytes()
    except OSError:
        return None


def _run_declared_windows(root, plan):
    """Run the declared executable on Windows: the file is held open, compared with the path just before the start,
    and started by its path. The note says what the guarantee holds and what it does not."""
    status, handle = open_declared_windows(root, plan.executable, _NAME_STATUS)
    if handle is None:
        return checked(
            None,
            (
                examine_workspace.executable_defect(
                    plan.executable, status, plan.remedy
                ),
            ),
        )
    try:
        first = file_identity(os.fstat(handle))
        verdict = windows_unchanged(root, plan.executable, first, _NAME_STATUS)
        if verdict == "changed":
            return checked(
                None,
                (examine_workspace.executable_changed(plan.executable, plan.remedy),),
            )
        if verdict != "ok":
            return checked(
                None,
                (
                    examine_workspace.executable_defect(
                        plan.executable, verdict, plan.remedy
                    ),
                ),
            )
        sys.stderr.write(examine_workspace.windows_probe_note(plan.executable))
        sys.stderr.flush()
        result = _start(plan, executable=str(Path(root) / plan.executable))
    except OSError as error:
        return checked(
            None,
            (
                examine_workspace.executable_launch_failure(
                    plan.executable, error, plan.remedy
                ),
            ),
        )
    finally:
        os.close(handle)
    return _finished(result, plan)


def projection(root):
    listing = git_for_projection(root, ("ls-tree", "-r", "-z", "HEAD"))
    if isinstance(listing, Refused):
        return listing
    configured = _committed(root, packets.CONFIG_FILE)
    if isinstance(configured, Refused):
        return configured
    declared_public = packets.public_declaration(configured.value)
    if isinstance(declared_public, Refused):
        return declared_public
    uncommitted = examine_workspace.uncommitted_public_declaration(
        declared_public.value,
        packets.working_tree_declaration(_working_tree(root, packets.CONFIG_FILE)),
    )
    if uncommitted is not None:
        return checked(None, (uncommitted,))
    entries = packets.public_entries(
        listing.value, prose.examined_patterns(declared_public.value)
    )
    files = {}
    for name, identity in entries:
        content = git_for_projection(root, ("cat-file", "blob", identity))
        if isinstance(content, Refused):
            return content
        files[name] = content.value
    manifests = {}
    for name in examine_workspace.MANIFESTS:
        found = _committed(root, name)
        if isinstance(found, Refused):
            return found
        manifests[name] = found.value
    common = git_for_projection(
        root, ("rev-parse", "--path-format=absolute", "--git-common-dir")
    )
    if isinstance(common, Refused):
        return common
    declared = examine_workspace.declare(manifests)
    executables = {
        path: declared_status(root, path) for path in required_paths(declared)
    }
    planned = examine_workspace.public_projection(
        entries, files, declared, str(root), executables
    )
    if isinstance(planned, Refused):
        return planned
    return Built(
        (
            planned.value,
            (str(root), str(Path(os.fsdecode(common.value).strip()).parent.resolve())),
        )
    )


def inspect(projection, workspace, roots, flavour):
    real = real_path(workspace)
    try:
        if real.is_symlink():
            return checked(
                None,
                (examine_workspace.workspace_contaminated(("workspace symlink",)),),
            )
        return examine_workspace.inspect_workspace(
            projection,
            str(real),
            roots,
            enumerate_entries(real),
            flavour,
        )
    except OSError as error:
        return checked(None, (examine_workspace.workspace_contaminated((str(error),)),))


def _scope_key(handoff):
    return scope_key(str(Path(handoff).resolve()))


def _scope_records(records, handoff):
    """The record files of one examination scope: one per workspace it has left, in name order."""
    directory = Path(records)
    if not directory.is_dir():
        return []
    return sorted(directory.glob(record_glob(_scope_key(handoff))))


def _settle(record, outcome):
    """Drop the record once its workspace is gone; a kept workspace keeps it for a later attempt."""
    if outcome[0] != "kept":
        record.unlink(missing_ok=True)
    return outcome


def _own_layout(workspace):
    """Discard gate: remove only a non-symlink workspace whose top level is exactly public and scratch."""
    if workspace.is_symlink():
        return discard_refusal(True, ())
    try:
        names = [entry.name for entry in workspace.iterdir()]
    except OSError as error:
        return str(error)
    return discard_refusal(False, names)


def _record(records, handoff, workspace, candidate):
    """Name the workspace in the checkout's private record directory, so close can find it.

    The record keeps the candidate commit the prompt was built on, so the probe and the close
    read it later. It holds no time: an examination has no clock.
    """
    Path(records).mkdir(parents=True, exist_ok=True)
    name = record_name(_scope_key(handoff), workspace.name)
    entry = {"workspace": str(workspace), "candidate": candidate}
    (Path(records) / name).write_text(json.dumps(entry), encoding="utf-8")


def _new_workspace():
    """A new empty folder for one examination workspace, made in the real system temporary folder.

    A system folder reached through a symbolic link (macOS /var -> /private/var) would name the
    workspace by a path that is not its real path; the folder is resolved before the workspace is made.
    """
    real = Path(tempfile.gettempdir()).resolve()
    return Path(tempfile.mkdtemp(prefix=LOCATIONS.segment("examine.scratch"), dir=real))


def materialize(root, records, handoff, context):
    root = Path(root).resolve()
    flavour = host_flavour()
    planned = projection(root)
    if isinstance(planned, Refused):
        return planned
    started = suite_run.setup_check(root, planned.value[0].suites, context.environment)
    if isinstance(started, Refused):
        return started
    public, roots = planned.value
    head = git_for_projection(root, ("rev-parse", "--verify", "HEAD^{commit}"))
    if isinstance(head, Refused):
        return head
    value = head.value
    candidate = (value.decode("ascii") if isinstance(value, bytes) else value).strip()
    for outcome, path, reason in discard(records, handoff):
        if outcome == "kept":
            sys.stderr.write("\nKEPT " + path + " - " + reason + "\n")
    workspace = None
    try:
        workspace = _new_workspace()
        (workspace / "public").mkdir()
        (workspace / "scratch").mkdir()
        for name, content in public.files:
            target = workspace / "public" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            target.chmod(0o444)
        inspected = inspect(public, workspace, roots, flavour)
        if isinstance(inspected, Refused):
            shutil.rmtree(workspace)
            return inspected
        _record(records, handoff, workspace, candidate)
        return inspected
    except OSError as error:
        if workspace is not None:
            shutil.rmtree(workspace, ignore_errors=True)
        return checked(
            None,
            (
                Defect(
                    "InputUnreadable: " + str(workspace or tempfile.gettempdir()),
                    str(error),
                    "Make the system temporary directory writable and rebuild the examine prompt.",
                ),
            ),
        )


def _recorded_workspace(record):
    try:
        return Path(json.loads(record.read_text(encoding="utf-8"))["workspace"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _remove(record, gate):
    """One record's outcome: removed, gone (already absent) or kept, with its reason.

    gate(workspace) returns the reason to keep the workspace, or None to allow its removal.
    """
    workspace = _recorded_workspace(record)
    if workspace is None:
        return "kept", str(record), "its record cannot be read"
    if not workspace.name.startswith(WORKSPACE_PREFIX):
        return "kept", str(workspace), "its name is not an examination workspace name"
    if not workspace.is_symlink() and not workspace.exists():
        return "gone", str(workspace), "it is already absent"
    reason = gate(workspace)
    if reason:
        return "kept", str(workspace), reason
    try:
        shutil.rmtree(workspace)
    except OSError as error:
        return "kept", str(workspace), str(error)
    return "removed", str(workspace), ""


def retire(root, records, handoff):
    """Remove each examination workspace recorded for one scope, once its inspection is clean.

    An accepted close calls this after publication. Returns one (outcome, path, reason) per
    record of the scope, or () when the scope has none. A removed or absent workspace loses its
    record; a kept one keeps its record so a later close names it again. Other scopes' records
    are never read.
    """
    records_of_scope = _scope_records(records, handoff)
    flavour = host_flavour()
    if not records_of_scope:
        return ()
    planned = projection(root)
    if isinstance(planned, Refused):
        reason = "; ".join(d.what for d in planned.defects)
        return tuple(
            _settle(record, ("kept", str(record), reason))
            for record in records_of_scope
        )
    public, roots = planned.value

    def gate(workspace):
        verdict = inspect(public, workspace, roots, flavour)
        if isinstance(verdict, Refused):
            return "; ".join(d.what for d in verdict.defects)
        return None

    return tuple(_settle(record, _remove(record, gate)) for record in records_of_scope)


def discard(records, handoff):
    """Remove each workspace recorded for one scope on its re-prompt or abort, when its top level
    is exactly public and scratch. Nothing is published by those steps, so this top-level guard is
    the whole gate; a workspace failing it is kept with its record and reported kept. Returns one
    (outcome, path, reason) per record of the scope, or () when the scope has none.
    """
    return tuple(
        _settle(record, _remove(record, _own_layout))
        for record in _scope_records(records, handoff)
    )


def _read_path(workspace, path, flavour):
    public = workspace / "public"
    target = public / path
    symlink = any(
        part.is_symlink()
        for part in (target, *target.parents)
        if part != workspace.parent
    )
    return examine_workspace.prepare_read(
        ExaminationWorkspace(str(workspace), (), flavour),
        path,
        str(target.resolve()),
        symlink,
        flavour,
    )


def _start(plan, **placement):
    """Start the plan's command with its environment, its output kept, and its time limit; placement says how it starts."""
    return run_bounded(
        BoundedStart(
            plan.argv,
            plan.cwd,
            dict(plan.environment),
            plan.timeout.seconds,
            placement=placement,
        )
    )


def _finished(result, plan):
    """The command's output passed through and its exit status, or the refusal of a command ended at its timeout."""
    if isinstance(result, ProcessTimedOut):
        return checked(
            None, (examine_workspace.probe_timed_out(plan.name, plan.timeout),)
        )
    return pass_through_output(result, plan.candidate)


def run(root, workspace, action, arguments, context):
    root = Path(root).resolve()
    workspace = real_path(workspace)
    flavour = host_flavour()
    planned = projection(root)
    if isinstance(planned, Refused):
        return planned
    public, roots = planned.value
    inspected = inspect(public, workspace, roots, flavour)
    if isinstance(inspected, Refused):
        return inspected
    if action in ("suite", "approve"):
        return suite_run.act(
            action,
            ExaminedWorkspace(root, workspace, public),
            tuple(arguments),
            context,
        )
    if action == "read":
        ready = _read_path(workspace, arguments[0] if arguments else ".", flavour)
        if isinstance(ready, Refused):
            return ready
        try:
            target = Path(ready.value.path)
            if target.is_dir():
                sys.stdout.write(
                    "".join(
                        p.name + ("/" if p.is_dir() else "") + "\n"
                        for p in sorted(target.iterdir())
                    )
                )
            elif target.is_file():
                sys.stdout.buffer.write(target.read_bytes())
            else:
                return checked(
                    None,
                    (
                        Defect(
                            "ReadRefused: " + str(arguments),
                            "The path is not in the public projection of this workspace, or is not a regular file in it.",
                            "List the public directory with nwdes examine read --workspace W and choose a listed path; a document outside the projection becomes readable only when the operator declares it under examine.public in the committed .nwave/config.json and rebuilds the examine prompt.",
                        ),
                    ),
                )
        except OSError as error:
            return checked(
                None,
                (
                    Defect(
                        "ReadRefused: " + str(arguments),
                        str(error),
                        "Read an accessible public document with nwdes examine read --workspace W.",
                    ),
                ),
            )
        return 0
    argv = tuple(arguments[1:] if arguments[:1] == ["--"] else arguments)
    resolved = tuple(
        str(
            (
                workspace
                / "scratch"
                / (arg.split("=", 1)[1] if arg.startswith("--") and "=" in arg else arg)
            ).resolve()
        )
        for arg in argv[1:]
    )
    ready = examine_workspace.prepare_probe(
        public,
        inspected.value,
        argv,
        resolved,
        ProbeRuntime(
            str(root), sys.executable, (root / "src").is_dir(), context.environment
        ),
        flavour,
    )
    if isinstance(ready, Refused):
        return ready
    plan = ready.value
    if plan.executable is not None:
        return _run_declared(root, plan)
    try:
        result = _start(plan)
    except OSError as error:
        return checked(
            None,
            (
                Defect(
                    "InputUnreadable: probe interpreter",
                    str(error),
                    "Restore the running Python interpreter and retry nwdes examine probe.",
                ),
            ),
        )
    return _finished(result, plan)


def _run_declared(root, plan):
    """Run the declared executable that was checked, passing its exit and streams through. The program
    is started through /dev/fd/N, the very file the descriptor walk checked. Where the system refuses
    that start for permission, the same file is verified again and started by its path; a file that
    changed or became a link in between is refused and not started."""
    if on_windows():
        return _run_declared_windows(root, plan)
    status, handle = open_declared(root, plan.executable, _NAME_STATUS)
    if handle is None:
        return checked(
            None,
            (
                examine_workspace.executable_defect(
                    plan.executable, status, plan.remedy
                ),
            ),
        )
    first = file_identity(os.fstat(handle))
    try:
        result = _start(plan, executable=f"/dev/fd/{handle}", pass_fds=(handle,))
    except OSError as error:
        if error.errno not in (errno.EACCES, errno.EPERM):
            return checked(
                None,
                (
                    examine_workspace.executable_launch_failure(
                        plan.executable, error, plan.remedy
                    ),
                ),
            )
        return _relaunch_by_path(root, plan, first, error)
    finally:
        os.close(handle)
    return _finished(result, plan)


def _relaunch_by_path(root, plan, first, refusal):
    """Start the declared file by its path, once it is verified again: a regular file with the identity
    verified before the descriptor start. The outcome line says the launch was by path."""
    status, handle = open_declared(root, plan.executable, _NAME_STATUS)
    if handle is None:
        return checked(
            None,
            (
                examine_workspace.executable_defect(
                    plan.executable, status, plan.remedy
                ),
            ),
        )
    try:
        if not same_file(first, file_identity(os.fstat(handle))):
            return checked(
                None,
                (examine_workspace.executable_changed(plan.executable, plan.remedy),),
            )
        sys.stderr.write(
            examine_workspace.launched_by_path_note(plan.executable, refusal)
        )
        sys.stderr.flush()
        result = _start(plan, executable=str(Path(root) / plan.executable))
    except OSError as error:
        return checked(
            None,
            (
                examine_workspace.executable_launch_failure(
                    plan.executable, error, plan.remedy
                ),
            ),
        )
    finally:
        os.close(handle)
    return _finished(result, plan)


def _rounds_path(records, handoff):
    return Path(records) / (_scope_key(handoff) + ".rounds")


def rounds_state(records, handoff):
    """The scope's rounds record: Built(None) when none is kept, Built(record) when it reads, else Refused."""
    path = _rounds_path(records, handoff)
    if not path.is_file():
        return checked(None, ())
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, ValueError):
        text = None
    return ExamineRoundsRecord.read(text, str(path))


def round_refusal(records, handoff, level, examine, owner_decision=None):
    """Refuse a new examination once the granted examinations are used up and the last one did not pass.

    ``examine`` is the catalog's examine limit; the decision is nwcore's examine rounds rule. With ``owner_decision``
    text, a refused examination is admitted: the decision is recorded on the scope first, so the examination it admits
    is counted and the refusal does not repeat.
    """
    state = rounds_state(records, handoff)
    if isinstance(state, Refused):
        return state
    defect = examine_rounds.refusal_of(
        state.value,
        examine,
        level,
        longer_level_command=examine_workspace.WORDING.longer_level_command,
    )
    if defect is None:
        return None
    if owner_decision is None:
        return checked(None, (_with_owner_hint(defect),))
    if not owner_decision.strip():
        return checked(
            None,
            (
                Defect(
                    "PartInvalid: --owner-decision",
                    "The owner decision is empty, so it cannot be recorded on the examination scope.",
                    "Give the decision as one text naming its author and the reason, for example "
                    "--owner-decision 'Ale: accept one more repair round for the card'.",
                ),
            ),
        )
    decided = examine_rounds.with_owner_decision(state.value, owner_decision)
    store_document(_rounds_path(records, handoff), decided.to_text().encode("utf-8"))
    return None


def _with_owner_hint(defect):
    """The refusal of an exhausted examination, naming how the owner admits one more examination (A28)."""
    return Defect(
        defect.what,
        defect.why,
        defect.how
        + " Or record the owner's decision to admit one more examination with "
        "--owner-decision TEXT (its author and the reason, as one non-empty text).",
    )


def last_candidate(records, handoff):
    """The candidate commit of the scope's last counted examination, or None when none recorded one."""
    state = rounds_state(records, handoff)
    if isinstance(state, Refused) or state.value is None or not state.value.iterations:
        return None
    return state.value.iterations[-1]["candidate"]


def record_examination(records, handoff, decision, *, limits=None, iteration=None):
    """Count one published examination of the scope; the record is replaced in one step. ``decision`` is the pair
    (outcome, counts a round): an examination that counts no round writes nothing. ``limits`` is the (examine limit,
    level name) pair of the scope, when known; an examination an owner decision admitted and that ended rejected is
    counted escalated."""
    outcome, counts = decision
    if not counts:
        return checked(None, ())
    state = rounds_state(records, handoff)
    if isinstance(state, Refused):
        return state
    if limits is not None and examine_rounds.escalates(
        state.value, limits[0], limits[1], outcome
    ):
        outcome = "escalated"
    if iteration is not None:
        iteration = {**iteration, "outcome": outcome}
    counted = examine_rounds.counted(state.value, outcome, iteration)
    path = _rounds_path(records, handoff)
    store_document(path, counted.to_text().encode("utf-8"))
    return checked(None, ())


def stale_candidates(records, handoff, head):
    """The candidate commits the scope's prompts recorded that differ from HEAD now."""
    found = []
    for record in _scope_records(records, handoff):
        try:
            candidate = json.loads(record.read_text(encoding="utf-8")).get("candidate")
        except (OSError, ValueError):
            continue
        if candidate is not None and candidate != head:
            found.append(candidate)
    return found
