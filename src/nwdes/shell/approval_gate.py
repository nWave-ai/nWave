"""The oracle approval gate and the candidate identity checks, shared by the commit, prompt and record verbs."""

import io
import os
import shutil
import tarfile
import tempfile
from collections.abc import Mapping
from functools import partial
from pathlib import Path, PurePosixPath

from nwcore.adapters.digest.content_digest import (
    content_digest,
    prefix_holds,
    prefix_record,
)
from nwcore.adapters.git_query import git_output
from nwcore.junit import approval_defects, reported_identities
from nwcore.junit.mutants import (
    read_mutants,
    survivors,
    unknown_targets,
    untargeted,
)
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwdes import drafts, handoff
from nwdes.configuration.approval_commands import APPROVAL_COMMANDS
from nwdes.configuration.locations import LOCATIONS
from nwdes.requirements_review_scope import RequirementsScope
from nwdes.shell import verification
from nwdes.shell.filesystem import read_file
from nwdes.shell.ports import Missing, Unreadable
from nwdes.shell.verb_support import (
    _commit_git,
    _document_ports,
    _head_blobs,
    _inspection_failure,
    _refusal,
    repository_path,
)


def _approval_record(root, directory, slice_id):
    """The slice's oracle review record: Built(None) when none is recorded, else Built(mapping)."""
    scope = drafts.review_scope("oracle", slice_id)
    if isinstance(scope, Refused):
        return scope
    record_path = str(
        Path(directory)
        / LOCATIONS.segment("feature.runs")
        / drafts.DraftKey("review", scope.value).filename
    )
    raw = read_file(str(Path(root) / record_path))
    if isinstance(raw, Missing):
        return Built(None)
    if isinstance(raw, Unreadable):
        return raw
    record = handoff.parse_json(raw, "review record")
    if isinstance(record, Refused):
        return record
    if not isinstance(record.value, Mapping):
        return checked(
            None,
            (
                Defect(
                    "HandoffInvalid: " + record_path,
                    "The review record is not a JSON object.",
                    "Rerun the oracle review so its record is published again.",
                ),
            ),
        )
    return Built(record.value)


def _feature_of(inspected):
    """The feature identity the handoff declares, or a placeholder when it cannot be read."""
    if inspected is None or isinstance(inspected.result, Refused):
        return "<feature>"
    return inspected.result.value.scope.id


def _approval_facts(root, approval, current, slice_id, inspected):
    """What the refusal names. An approval records one digest of all declared files, and an
    oracle approval may cover uncommitted bytes, so the approval commit is trusted only when the
    declared files it holds digest to the recorded digest. Then the changed paths are those that
    differ from it, and git show can restore them. Otherwise nothing is named as changed and no
    restore is offered: the changed paths are unknown.
    """
    commit = approval.get("commit")
    recorded = approval.get("content")
    paths = [path for path, _ in current]
    held = _head_blobs(root, commit, paths) if commit else None
    verified = (
        held is not None
        and not isinstance(held, Refused)
        and content_digest(held.value) == recorded
    )
    held = dict(held.value) if verified else {}
    changed = (
        tuple(path for path, data in current if held.get(path) != data)
        if verified
        else ()
    )
    design = (
        {}
        if inspected is None or isinstance(inspected.result, Refused)
        else (inspected.result.value.design or {})
    )
    sharing = {}
    for other in sorted(design.get("slices") or {}):
        if other == slice_id:
            continue
        declared = _oracle_paths(inspected, other)
        if isinstance(declared, Refused):
            continue
        shared = [path for path in changed if path in declared.value]
        if shared:
            sharing[other] = tuple(shared)
    return {
        "changed": changed,
        "commit": commit if verified else None,
        "verified": verified,
        "feature": _feature_of(inspected),
        "present": tuple(path for path in changed if held.get(path) is not None),
        "sharing": tuple(sorted(sharing.items())),
    }


def _approval_refusal(root, directory, slice_id, read_current, remedy):
    """Refuse once a slice's current oracle or support bytes differ from the approved ones.

    ``read_current`` returns the (path, bytes or None) pairs to compare; None when no review
    approved the slice, so nothing is checked. ``remedy`` is the pair (then, inspected): the step
    the caller takes after the restore, and the handoff that declares the slices, read the same
    way the oracle files are.
    """
    then, inspected = remedy
    record = _approval_record(root, directory, slice_id)
    if isinstance(record, Unreadable):
        return _inspection_failure((), (record,))
    if isinstance(record, Refused):
        return _refusal(record.defects)
    if record.value is None:
        return None
    current = read_current()
    if isinstance(current, Refused):
        return _refusal(current.defects)
    digest = content_digest(current.value)
    if prefix_holds(record.value.get("prefix"), current.value):
        return None
    recorded = record.value.get("content")
    facts = (
        _approval_facts(root, record.value, current.value, slice_id, inspected)
        if recorded != digest
        else None
    )
    verdict = approval_defects.oracle_approval(
        APPROVAL_COMMANDS, slice_id, recorded, digest, then, facts
    )
    return _refusal(verdict.defects) if isinstance(verdict, Refused) else None


def _approved_slice_paths(root, directory, slice_id, read_current):
    """The slice's oracle and support paths whose current bytes its oracle review approved.

    Nothing counts as approved without a recorded review and readable bytes. The bytes then count
    when they equal the approved ones, or when the record carries approved prefixes that still hold:
    the same comparison _approval_refusal makes.
    """
    record = _approval_record(root, directory, slice_id)
    if not isinstance(record, Built) or record.value is None:
        return frozenset()
    recorded = record.value.get("content")
    current = read_current()
    if isinstance(current, Refused):
        return frozenset()
    if not prefix_holds(record.value.get("prefix"), current.value):
        if recorded is None:
            return frozenset()
        verdict = approval_defects.oracle_approval(
            APPROVAL_COMMANDS,
            slice_id,
            recorded,
            content_digest(current.value),
            "commit them",
        )
        if isinstance(verdict, Refused):
            return frozenset()
    return frozenset(path for path, _ in current.value)


def _approved_oracle_paths(root, directory, ports, inspected):
    """The oracle and support paths the oracle review approved, across every designed slice."""
    slices = (inspected.result.value.design or {}).get("slices") or {}
    return frozenset().union(
        *(
            _approved_slice_paths(
                root,
                directory,
                slice_id,
                partial(_oracle_files, ports, root, inspected, slice_id),
            )
            for slice_id in slices
        )
    )


def _refuse_changed_oracle(args, previous):
    """Refuse a crafter prompt whose oracle bytes differ from the approved oracle review, or whose
    working tree fails an identity the slice approved."""
    directory = repository_path(
        Path(os.path.relpath(Path(args.handoff).absolute().parent, args.repo_root))
    )
    refusal = _approval_refusal(
        args.repo_root,
        directory,
        args.slice,
        lambda: _oracle_files(
            _document_ports(args), args.repo_root, previous, args.slice
        ),
        ("rebuild this prompt", previous),
    )
    if refusal is not None:
        return refusal
    return _refuse_working_identities(args, directory, previous)


def _refuse_working_identities(args, directory, previous):
    """Refuse a crafter prompt whose working tree fails an identity the slice approved. The declared
    command and each declared mutant run on a copy of the working tree, as a candidate close runs
    them on the committed candidate, so the uncommitted bytes the prompt would render are judged."""
    if isinstance(previous.result, Refused):
        return None
    declared = ((previous.result.value.design or {}).get("slices") or {}).get(
        args.slice
    )
    if not declared:
        return None
    record = _approval_record(args.repo_root, directory, args.slice)
    if isinstance(record, Unreadable):
        return _inspection_failure((), (record,))
    if isinstance(record, Refused):
        return _refusal(record.defects)
    if record.value is None or record.value.get("identities") is None:
        return None
    if not declared.get("report"):
        return _refusal(
            (
                approval_defects.report_undeclared(
                    APPROVAL_COMMANDS, args.slice, _feature_of(previous)
                ),
            )
        )
    with tempfile.TemporaryDirectory(
        prefix=LOCATIONS.segment("working.scratch")
    ) as scratch:
        tree = Path(scratch) / "working"
        shutil.copytree(args.repo_root, tree, ignore=shutil.ignore_patterns(".git"))
        defects = _candidate_defects(
            tree, Path(scratch), args.slice, record.value, declared
        )
    return _refusal(defects) if defects else None


def _oracle_paths(inspected, slice_id):
    """The slice's declared oracle and support paths, or the handoff refusal."""
    if inspected is None:
        return Built(())
    if isinstance(inspected.result, Refused):
        return inspected.result
    design = inspected.result.value.design or {}
    declared = (design.get("slices") or {}).get(slice_id) or {}
    return Built(
        tuple(
            path
            for path in (
                declared.get("oracle"),
                *(declared.get("supports") or ()),
                declared.get("mutants"),
            )
            if path
        )
    )


def _oracle_files(ports, root, inspected, slice_id):
    """The slice's oracle and supports as (path, bytes or None) pairs read from the checkout."""
    paths = _oracle_paths(inspected, slice_id)
    if isinstance(paths, Refused):
        return paths
    confined = ports.confinement(paths.value)
    if isinstance(confined, Refused):
        return confined
    pairs = []
    for path in paths.value:
        raw = read_file(str(Path(root) / path))
        if isinstance(raw, Unreadable):
            return checked(
                None,
                (
                    Defect(
                        "InputUnreadable: " + path,
                        raw.reason,
                        "Make the slice's oracle and supports readable from the checkout before reviewing them.",
                    ),
                ),
            )
        pairs.append((path, None if isinstance(raw, Missing) else raw))
    return Built(tuple(pairs))


def _head_oracle_files(ports, root, inspected, slice_id):
    """The slice's oracle and supports as committed at HEAD: (path, bytes or None) pairs."""
    paths = _oracle_paths(inspected, slice_id)
    if isinstance(paths, Refused):
        return paths
    confined = ports.confinement(paths.value)
    if isinstance(confined, Refused):
        return confined
    return _head_blobs(root, "HEAD", paths.value)


def _refuse_committed_oracles(args, ports, scope):
    """Refuse a candidate close whose committed oracle or support bytes differ from an approval."""
    inspected = handoff.inspect_handoff(scope.handoff_bytes)
    if isinstance(inspected.result, Refused):
        return _refusal(inspected.result.defects)
    design = inspected.result.value.design or {}
    for slice_id in sorted(design.get("slices") or {}):
        refusal = _approval_refusal(
            args.repo_root,
            scope.directory,
            slice_id,
            partial(_head_oracle_files, ports, args.repo_root, inspected, slice_id),
            ("commit them, then rerun the candidate close", inspected),
        )
        if refusal is not None:
            return refusal
    return None


def unverified_oracle_lines(root, directory, inspected, slices=None):
    """One COULD NOT VERIFY line for each slice that declares an oracle and has no oracle review record (t-1133): nothing
    compared its oracle with an approved copy. slices names the slices to read, in order; None reads every declared slice.
    Nothing prints for a slice that has a record or declares no oracle. An unreadable record is refused where it is read."""
    if inspected is None or isinstance(inspected.result, Refused):
        return ()
    declared = (inspected.result.value.design or {}).get("slices") or {}
    lines = []
    for slice_id in sorted(declared) if slices is None else slices:
        if not (declared.get(slice_id) or {}).get("oracle"):
            continue
        record = _approval_record(root, directory, slice_id)
        if isinstance(record, Built) and record.value is None:
            lines.append(
                approval_defects.oracle_unverified(APPROVAL_COMMANDS, slice_id)
            )
    return tuple(lines)


def unverified_packet_lines(root, handoff_path, inspected):
    """The COULD NOT VERIFY lines for the handoff a review or examine packet reads (t-1133). They go to stderr: the
    packet's stdout is the packet bytes the reviewer and the prompt bind, and it does not change."""
    if handoff_path is None or inspected is None:
        return ()
    directory = repository_path(
        Path(os.path.relpath(Path(handoff_path).absolute().parent, root))
    )
    return unverified_oracle_lines(root, directory, inspected)


def _inside(tree, declared):
    """The path of a root-relative declared file inside tree, or None when it escapes tree."""
    root = Path(tree).resolve()
    path = (root / declared).resolve()
    return path if path.is_relative_to(root) and path != root else None


def _run_declared(tree, declared):
    """The bytes of the declared JUnit report after the declared commands ran in tree, or None when
    none was written. Only ever called with a copy of the checkout or of the candidate. The report
    is removed before the run as well: a report already present (a user's file, or one left by an
    earlier run) must not answer for a command that writes none. The command runs with the user's
    permissions; a copy is not a sandbox."""
    path = _inside(tree, declared["report"])
    if path is None:
        return None
    path.unlink(missing_ok=True)
    if not verification.run_declared(declared.get("verification") or (), tree):
        return None
    data = path.read_bytes() if path.is_file() else None
    path.unlink(missing_ok=True)
    return data


def _observed(data):
    """The identities a report names with their outcomes; None when no report was read."""
    return None if data is None else reported_identities.read_report(data)


def _approval_identities(args, scope, slice_id, files):
    """The approval fields of an accepted oracle review of a slice. With --report: the identities
    its report names with their observed outcomes, beside the approved prefix of each declared
    file. The declared commands run in a copy of the checkout, so the checkout and its uncommitted
    bytes are never written. Without a report nothing runs and only the prefix is recorded, so a
    later slice that appends to a shared file keeps this approval; Built(None) when a declared file
    is absent."""
    inspected = handoff.inspect_handoff(scope.handoff_bytes)
    if isinstance(inspected.result, Refused):
        return inspected.result
    declared = ((inspected.result.value.design or {}).get("slices") or {}).get(
        slice_id
    ) or {}
    if not declared.get("report"):
        prefix = prefix_record(files)
        return Built(None if prefix is None else {"prefix": prefix})
    if declared.get("mutants"):
        read = read_mutants(dict(files).get(declared["mutants"]))
        if read is None:
            return checked(
                None,
                (approval_defects.mutants_malformed(slice_id, declared["mutants"]),),
            )
    with tempfile.TemporaryDirectory(
        prefix=LOCATIONS.segment("approval.scratch")
    ) as scratch:
        checkout = Path(scratch) / "checkout"
        shutil.copytree(args.repo_root, checkout, ignore=shutil.ignore_patterns(".git"))
        outcomes = _observed(_run_declared(checkout, declared))
        mutants = (
            read_mutants(_inside_bytes(checkout, declared.get("mutants"))) or ()
            if declared.get("mutants")
            else ()
        )
    if outcomes is None:
        return checked(
            None,
            (
                approval_defects.report_missing(
                    APPROVAL_COMMANDS, slice_id, declared["report"]
                ),
            ),
        )
    if not outcomes:
        return checked(
            None,
            (
                approval_defects.report_empty(
                    APPROVAL_COMMANDS, slice_id, declared["report"]
                ),
            ),
        )
    where = declared.get("mutants") or "the slice (no --mutants declared)"
    defects = (
        *(
            approval_defects.identity_untargeted(
                APPROVAL_COMMANDS, slice_id, identity, where
            )
            for identity in untargeted(outcomes, mutants)
        ),
        *(
            approval_defects.mutant_target_unknown(slice_id, target, where)
            for target in unknown_targets(outcomes, mutants)
        ),
    )
    if defects:
        return checked(None, defects)
    approval = {"identities": dict(outcomes)}
    prefix = prefix_record(files)
    if prefix is not None:
        approval["prefix"] = prefix
    return Built(approval)


def _inside_bytes(tree, declared):
    """The bytes of a root-relative declared file inside tree, or None when absent or outside it."""
    path = _inside(tree, declared)
    return path.read_bytes() if path is not None and path.is_file() else None


def _extract_head(root, tree):
    """The committed candidate (HEAD) extracted into tree: the bytes a candidate close judges."""
    archive = _commit_git(root, ("archive", "--format=tar", "HEAD"))
    if isinstance(archive, Refused):
        return archive
    try:
        with tarfile.open(fileobj=io.BytesIO(archive.value)) as opened:
            opened.extractall(tree, filter="data")
    except (tarfile.TarError, OSError) as error:
        return checked(
            None,
            (
                Defect(
                    "InputUnreadable: candidate archive",
                    str(error),
                    "Commit the candidate and run the close from its Git checkout again.",
                ),
            ),
        )
    return Built(None)


def _candidate_defects(candidate, scratch, slice_id, approval, declared):
    """The defects one approved slice raises on the candidate: its live identities first; then, when
    those all pass, each declared mutant run on a copy of the candidate, which must make each
    identity it targets fail. A mutant whose old text does not occur exactly once is refused."""
    identities = approval["identities"]
    report = declared["report"]
    live = _observed(_run_declared(candidate, declared))
    defects = [
        approval_defects.identity_outcome(
            APPROVAL_COMMANDS, slice_id, identity, outcome, report
        )
        for identity, outcome in reported_identities.not_passing(identities, live)
    ]
    if defects:
        return tuple(defects)
    mutants_path = declared.get("mutants")
    mutants = (
        read_mutants(_inside_bytes(candidate, mutants_path)) if mutants_path else ()
    )
    if mutants is None:
        return (approval_defects.mutants_malformed(slice_id, mutants_path),)
    defects = []
    for number, mutant in enumerate(mutants):
        description = repr(mutant["old"]) + " in " + mutant["path"]
        run = scratch / (slice_id + "-mutant-" + str(number))
        shutil.copytree(candidate, run)
        target = _inside(run, mutant["path"])
        try:
            text = (
                target.read_text(encoding="utf-8")
                if target is not None and target.is_file()
                else ""
            )
        except (OSError, UnicodeDecodeError):
            text = ""
        count = text.count(mutant["old"])
        if count != 1:
            defects.append(
                approval_defects.mutant_not_applied(slice_id, description, count)
            )
            continue
        target.write_text(text.replace(mutant["old"], mutant["new"]), encoding="utf-8")
        observed = _observed(_run_declared(run, declared))
        defects.extend(
            approval_defects.mutant_survives(
                APPROVAL_COMMANDS, slice_id, identity, description, outcome
            )
            for identity, outcome in survivors(mutant, observed)
        )
    return tuple(defects)


def _refuse_live_identities(args, scope):
    """Refuse a candidate close unless, for each slice whose approval recorded identities, the
    declared commands on the committed candidate report every identity pass, and each declared
    mutant, run on a copy of the candidate, fails each identity it targets. An approval without
    identities keeps the whole-file rule alone."""
    inspected = handoff.inspect_handoff(scope.handoff_bytes)
    if isinstance(inspected.result, Refused):
        return _refusal(inspected.result.defects)
    slices = (inspected.result.value.design or {}).get("slices") or {}
    checks = []
    for slice_id in sorted(slices):
        record = _approval_record(args.repo_root, scope.directory, slice_id)
        if isinstance(record, Unreadable):
            return _inspection_failure((), (record,))
        if isinstance(record, Refused):
            return _refusal(record.defects)
        if record.value is None or record.value.get("identities") is None:
            continue
        declared = slices[slice_id] or {}
        if not declared.get("report"):
            return _refusal(
                (
                    approval_defects.report_undeclared(
                        APPROVAL_COMMANDS, slice_id, _feature_of(inspected)
                    ),
                )
            )
        checks.append((slice_id, record.value, declared))
    if not checks:
        return None
    with tempfile.TemporaryDirectory(
        prefix=LOCATIONS.segment("candidate.scratch")
    ) as scratch:
        candidate = Path(scratch) / "candidate"
        candidate.mkdir()
        extracted = _extract_head(args.repo_root, candidate)
        if isinstance(extracted, Refused):
            return _refusal(extracted.defects)
        defects = []
        for slice_id, approval, declared in checks:
            defects.extend(
                _candidate_defects(
                    candidate, Path(scratch), slice_id, approval, declared
                )
            )
    return _refusal(tuple(defects)) if defects else None


def _judged_paths(root, scope):
    """The paths the review judges. A requirements review judges the feature handoff, whose product part it reads: it runs
    before DESIGN, so it has no declared design to judge. Any other review judges the declared design, with the facts git and
    the disk show of each declared path; an undeclared, empty or unprovable scope is refused."""
    if isinstance(scope.key.scope, RequirementsScope):
        return Built((repository_path(Path(scope.destinations.handoff)),))
    inspected = handoff.inspect_handoff(scope.handoff_bytes)
    if isinstance(inspected.result, Refused):
        return inspected.result
    design = inspected.result.value.design
    declared = drafts.scope_declarations(design, scope.key.scope)
    if isinstance(declared, Refused):
        return declared
    facts = _path_facts(root, declared.value)
    if isinstance(facts, Refused):
        return facts
    return drafts.scope_paths(design, scope.key.scope, facts.value)


def _path_facts(root, declared):
    """(declared path, kind) pairs the checkout shows: symlinks, directories and git-ignored paths.
    Only spellings that name a repository-relative file reach git or the disk."""
    spelled = tuple(path for path in declared if drafts.spelling_problem(path) is None)
    linked = frozenset(path for path in spelled if _behind_symlink(root, path))
    ignored = _ignored_paths(
        root, tuple(path for path in spelled if path not in linked)
    )
    if isinstance(ignored, Refused):
        return ignored
    facts = []
    for path in spelled:
        if path in linked:
            facts.append((path, "symlink"))
        elif (Path(root) / path).is_dir():
            facts.append((path, "directory"))
        if path in ignored.value:
            facts.append((path, "ignored"))
    return Built(tuple(facts))


def _behind_symlink(root, path):
    """True when the declared path or a directory above it is a symbolic link: git status never
    reports a change behind a link, and check-ignore refuses such a path outright."""
    parts = PurePosixPath(path).parts
    return any(
        Path(root, *parts[:depth]).is_symlink() for depth in range(1, len(parts) + 1)
    )


def _ignored_paths(root, paths):
    """The declared paths git reports as ignored. NUL-separated in and out, so git never quotes a
    non-ASCII or unusual name; no paths means no git call."""
    from nwcore.git.environment import without_git_variables

    if not paths:
        return Built(frozenset())
    feed = b"".join(path.encode("utf-8", "surrogateescape") + b"\0" for path in paths)
    result = git_output(
        root,
        ("check-ignore", "-z", "--stdin"),
        environment=without_git_variables(os.environ),
        how="Run from the candidate git checkout with git on PATH before recording or reviewing evidence.",
        what="InputUnreadable: git check-ignore",
        allowed=(0, 1),
        stdin=feed,
    )
    if isinstance(result, Refused):
        return result
    return Built(
        frozenset(
            name
            for name in result.value.decode("utf-8", "surrogateescape").split("\0")
            if name
        )
    )
