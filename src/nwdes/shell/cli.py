"""Driving CLI: decode inputs, call the pure core, enact declared output plans."""

from __future__ import annotations

import os
import shlex
import sys
import time
from contextlib import nullcontext
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

from nwcore.adapters.digest.content_digest import (
    content_digest,
)
from nwcore.adapters.git_query import in_worktree
from nwcore.adapters.rigor.limits_catalog import LimitsCatalog
from nwcore.cli.usage_error import UsageError
from nwcore.cli.utf8_streams import utf8_output_streams
from nwcore.configuration.opt_out import opt_out_sentence
from nwcore.domain.documents.adr.ratified_at import RatifiedAt
from nwcore.domain.documents.output import Output
from nwcore.domain.documents.output_kind import OutputKind
from nwcore.domain.documents.output_set import OutputSet
from nwcore.domain.flow.verb_route import find_handler, row
from nwcore.domain.schema.unavailable_input import UnavailableInput
from nwcore.examine.resolve import resolved_examine_level
from nwcore.record.edit import Set
from nwcore.record.empty import EMPTY
from nwcore.record.freeze import freeze
from nwcore.record.record import Record
from nwcore.result.checks import checked, refuse
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwcore.review.derived_verdict import DerivedAccepted
from nwcore.review.frozen_questions import printed_rows
from nwcore.review.render_questions import question_line
from nwcore.review.review_findings import review_findings
from nwcore.review.review_rounds import ReviewRounds
from nwcore.review.verdict_outcome import verdict_outcome
from nwdes import grammar
from nwdes.configuration import keys
from nwdes.configuration.locations import LOCATIONS
from nwdes.configuration.verb_reads import role_reads
from nwdes.destinations import (
    READABLE_BRIEF_DEFAULT,
    CommitLocations,
    Destinations,
    pages_enabled,
    resolve,
)
from nwdes.shell import grammar_catalog
from nwdes.shell.deferred_module import DeferredModule, deferred_function
from nwdes.shell.examine_context import ExamineContext
from nwdes.shell.ports import (
    AssetMissing,
    AssetUnreadable,
    DocumentPorts,
    IOFailure,
    Missing,
    Unreadable,
)


if TYPE_CHECKING:
    from nwdes.shell.verb_support import _RoleInputs

# The verb and shared modules load on the first read of a name they bind: help reads none of them (t-1142).
class_decision_gate = DeferredModule("nwdes.class_decision_gate")
commits = DeferredModule("nwdes.commits")
drafts = DeferredModule("nwdes.drafts")
handoff = DeferredModule("nwdes.handoff")
jev_access = DeferredModule("nwdes.jev_access")
packets = DeferredModule("nwdes.packets")
prompts = DeferredModule("nwdes.prompts")
examine_acceptance = DeferredModule("nwdes.shell.examine_acceptance")
probe = DeferredModule("nwdes.shell.probe")
review_round = DeferredModule("nwdes.shell.review_round")
rewalk_round = DeferredModule("nwdes.shell.rewalk_round")
_parser_module = DeferredModule("nwdes.shell.parser")

_adr = deferred_function("nwdes.shell.adr_verb", "_adr")
_lane = deferred_function("nwdes.shell.lane_verb", "_lane")
_measure = deferred_function("nwdes.shell.measure_verb", "_measure")
_work_set = deferred_function("nwdes.shell.work_verb", "_work_set")
_document_content = deferred_function(
    "nwdes.shell.document_content_verb", "_document_content"
)
_acceptance_context = deferred_function(
    "nwdes.shell.document_verb", "_acceptance_context"
)
_delta = deferred_function("nwdes.shell.document_verb", "_delta")
_document = deferred_function("nwdes.shell.document_verb", "_document")
_scope_flag = deferred_function("nwdes.shell.document_verb", "_scope_flag")
_work_size = deferred_function("nwdes.shell.document_verb", "_work_size")
_commit = deferred_function("nwdes.shell.commit_verb", "_commit")
_discard_workspace = deferred_function("nwdes.shell.commit_verb", "_discard_workspace")
_examine_limits = deferred_function("nwdes.shell.commit_verb", "_examine_limits")
_publish_role_close = deferred_function(
    "nwdes.shell.commit_verb", "_publish_role_close"
)
_published_decision = deferred_function(
    "nwdes.shell.commit_verb", "_published_decision"
)
_reported_close = deferred_function("nwdes.shell.commit_verb", "_reported_close")
_retire_workspaces = deferred_function("nwdes.shell.commit_verb", "_retire_workspaces")
_stale_candidate = deferred_function("nwdes.shell.commit_verb", "_stale_candidate")
_approval_identities = deferred_function(
    "nwdes.shell.approval_gate", "_approval_identities"
)
_judged_paths = deferred_function("nwdes.shell.approval_gate", "_judged_paths")
_oracle_files = deferred_function("nwdes.shell.approval_gate", "_oracle_files")
_refuse_changed_oracle = deferred_function(
    "nwdes.shell.approval_gate", "_refuse_changed_oracle"
)
_refuse_committed_oracles = deferred_function(
    "nwdes.shell.approval_gate", "_refuse_committed_oracles"
)
_refuse_live_identities = deferred_function(
    "nwdes.shell.approval_gate", "_refuse_live_identities"
)
unverified_oracle_lines = deferred_function(
    "nwdes.shell.approval_gate", "unverified_oracle_lines"
)
unverified_packet_lines = deferred_function(
    "nwdes.shell.approval_gate", "unverified_packet_lines"
)
decode_utf8 = deferred_function("nwdes.shell.asset_tree", "decode_utf8")
read_asset = deferred_function("nwdes.shell.asset_tree", "read_asset")
check_paths = deferred_function("nwdes.shell.filesystem", "check_paths")
read_file = deferred_function("nwdes.shell.filesystem", "read_file")
remove_paths = deferred_function("nwdes.shell.filesystem", "remove_paths")
write_outputs = deferred_function("nwdes.shell.filesystem", "write_outputs")
_status_entries = deferred_function("nwdes.shell.git", "_status_entries")
_commit_failure = deferred_function("nwdes.shell.verb_support", "_commit_failure")
_commit_git = deferred_function("nwdes.shell.verb_support", "_commit_git")
_commit_locations = deferred_function("nwdes.shell.verb_support", "_commit_locations")
_commit_lock = deferred_function("nwdes.shell.verb_support", "_commit_lock")
_consent_tiers = deferred_function("nwdes.shell.verb_support", "_consent_tiers")
_declared_brief = deferred_function("nwdes.shell.verb_support", "_declared_brief")
_declared_entry = deferred_function("nwdes.shell.verb_support", "_declared_entry")
_declared_jev = deferred_function("nwdes.shell.verb_support", "_declared_jev")
_document_ports = deferred_function("nwdes.shell.verb_support", "_document_ports")
_emit = deferred_function("nwdes.shell.verb_support", "_emit")
_examination_failure = deferred_function(
    "nwdes.shell.verb_support", "_examination_failure"
)
_handoff_scope = deferred_function("nwdes.shell.verb_support", "_handoff_scope")
_inspection_failure = deferred_function(
    "nwdes.shell.verb_support", "_inspection_failure"
)
_installed_root = deferred_function("nwdes.shell.verb_support", "_installed_root")
_pinned_ports = deferred_function("nwdes.shell.verb_support", "_pinned_ports")
_read_handoff_diff = deferred_function("nwdes.shell.verb_support", "_read_handoff_diff")
_read_inputs = deferred_function("nwdes.shell.verb_support", "_read_inputs")
_recorded_scope = deferred_function("nwdes.shell.verb_support", "_recorded_scope")
_refusal = deferred_function("nwdes.shell.verb_support", "_refusal")
_resolve_destinations = deferred_function(
    "nwdes.shell.verb_support", "_resolve_destinations"
)
_review_git = deferred_function("nwdes.shell.verb_support", "_review_git")
_role_effect_failure = deferred_function(
    "nwdes.shell.verb_support", "_role_effect_failure"
)
_role_values = deferred_function("nwdes.shell.verb_support", "_role_values")
repository_path = deferred_function("nwdes.shell.verb_support", "repository_path")


def bound_grammar():
    """The grammar module with its command catalog bound: the shell edge hands it to the drivers that read it."""
    grammar_catalog.ensure_bound()
    return grammar


def _load_policy():
    """The composition root's one read of policy.toml, checked against the record shape."""
    try:
        text = (Path(__file__).resolve().parents[1] / "policy.toml").read_text("utf-8")
    except (OSError, UnicodeError) as error:
        return refuse(
            "InputUnreadable: policy.toml",
            str(error),
            "Restore src/nwdes/policy.toml from the installed package.",
        )
    return handoff.parse_policy(text)


def _help_text(verb, action, loaded):
    """The help of a verb: under the distributed policy for a draft kind; the base grammar, opened by
    one NOTE, when that policy did not load; the base grammar for every other verb (loaded is None)."""
    if loaded is None:
        return grammar.help_text(verb, action)
    if isinstance(loaded, Refused):
        base = grammar.help_text(verb, action)
        if isinstance(base, Refused):
            return base
        return Built(grammar.policy_notice(loaded.defects) + base.value)
    return grammar.help_text(verb, action, policy=loaded.value)


def _review_history(repo_root, record, working, reads=None):
    """The review records of one record path, oldest first: the committed history, then the working copy when it is a file.
    A record that cannot be read refuses, since a skipped round would change what the round asks."""
    committed = _review_raw(repo_root, record, None, reads)
    if isinstance(committed, Refused):
        return committed
    if isinstance(working, Unreadable):
        return _review_raw(repo_root, record, working, reads)
    own = (working,) if isinstance(working, bytes) else ()
    return Built((*reversed(committed.value), *own))


def _round_rows(args, record, working, rows, head, reads=None):  # noqa: PLR0913, PLR0917 - the prompt's shared git reads are the sixth input of the round
    """The printed rows the review round asks (ADR-CORE-004 A7), with whether the review is reopened. Every row when git cannot
    read the checkout; otherwise the derivation over the record history. The prompt, the round-two packet, the answer
    admission and the close all read this one function. A commit the prompt already resolved proves that git reads the
    checkout, so that probe is not repeated."""
    if reads is None or reads.commit is None:
        if not in_worktree(args.repo_root, os.environ):
            return Built(review_round.Asked(False, tuple(rows)))
    history = _review_history(args.repo_root, record, working, reads)
    if isinstance(history, Refused):
        return history
    return Built(review_round.asked(args.repo_root, history.value, rows, head))


def _run_record(repo_root, handoff_arg, key):
    """The review record of a subject beside the handoff it reviews: the runs folder of the feature's directory."""
    relative = os.path.relpath(Path(handoff_arg).absolute(), Path(repo_root).absolute())
    return repository_path(
        Path(relative).parent / LOCATIONS.segment("feature.runs") / key.filename
    )


def _asked_review_rows(args, subject, slice_id, previous, reads=None):
    """The printed rows of a review subject that its round asks (ADR-CORE-004 A7), with whether the review is reopened. The
    record is the one the close of the same review uses, so the prompt, the packet and the close cannot disagree."""
    rows = printed_rows(subject, _work_size(previous))
    if args.handoff is None:
        return Built(review_round.Asked(False, tuple(rows)))
    scope = drafts.review_scope(subject, slice_id)
    if isinstance(scope, Refused):
        return scope
    record = _run_record(
        args.repo_root, args.handoff, drafts.DraftKey("review", scope.value)
    )
    head = (
        reads.commit
        if reads is not None and reads.named_head
        else rewalk_round.head_commit(args.repo_root)
    )
    return _round_rows(
        args,
        record,
        read_file(str(Path(args.repo_root) / record)),
        rows,
        head,
        reads,
    )


def _prompt_review_rows(args, plan, previous, reads=None):
    """The rows a review prompt asks: the subject its recipe names, at the record of this review."""
    recipe, inputs = plan.recipe, plan.inputs
    subject = (
        recipe.slice_review_subject
        if inputs.slice is not None and recipe.slice_review_subject is not None
        else recipe.review_subject
    )
    return _asked_review_rows(args, subject, inputs.slice, previous, reads)


def _scope_round_rows(args, ports, scope, subject, head):
    """The printed rows of the subject that this review's round asks, read from the record of this scope; a refusal when
    its handoff cannot be read or its record history cannot."""
    inspected = handoff.inspect_handoff(scope.handoff_bytes)
    if isinstance(inspected.result, Refused):
        return inspected.result
    record = scope.run_record_path()
    return _round_rows(
        args,
        record,
        ports.file(str(Path(args.repo_root) / record)),
        printed_rows(subject, _work_size(inspected)),
        head,
    )


def _review_verdict(scope, draft, subject, rows):
    """The verdict the answers of this review derive over the round's rows, or the refusal of what is still open."""
    inspected = handoff.inspect_handoff(scope.handoff_bytes)
    if isinstance(inspected.result, Refused):
        return inspected.result
    return drafts.review_verdict(
        draft,
        subject,
        rows,
        drafts.scope_flags(inspected.result.value.scope),
        getattr(scope.key.scope, "slice", None),
    )


def _answer_problems(args, ports, scope, values):
    """Every defect of the answer the verb gives, in one pass, or none when it is admitted: an id the round does not ask is refused."""
    rows = _scope_round_rows(
        args,
        ports,
        scope,
        values["subject"],
        rewalk_round.head_commit(args.repo_root),
    )
    if isinstance(rows, Refused):
        return rows.defects
    return drafts.review_answer_problems(values, rows.value.rows)


def _waiver_acceptance_gate(args, scope, edit):
    """A waiver is refused when its row may not be waived, and at the last allowed examination when it accepts nothing (A27)."""
    if not (
        isinstance(edit, Set) and edit.path[:1] == ("waivers",) and len(edit.path) == 2
    ):
        return None
    inspected = handoff.inspect_handoff(scope.handoff_bytes)
    if isinstance(inspected.result, Refused):
        return _refusal(inspected.result.defects)
    examination = inspected.result.value.examination
    facts = inspected.result.value.facts
    problems = handoff.waiver_row_problems(edit.path[1], examination, facts)
    if problems:
        return _refusal(problems)
    context = _acceptance_context(args, scope.destinations)
    if isinstance(context, Refused):
        return _refusal(context.defects)
    if context.value is None:
        return None
    spent = examine_acceptance.exhausted(*context.value)
    if isinstance(spent, Refused):
        return _refusal(spent.defects)
    if not spent.value:
        return None
    problems = handoff.accept_waiver_problems(edit.path[1], examination, facts)
    return _refusal(problems) if problems else None


def _jev_access_notice(consent: prompts.JevAuthorization) -> str | None:
    """Shell: one line naming the missing key when Jev is on and TYPESAFE_API_KEY is unset.

    A refusal and a working key print nothing; the jev line itself is printed elsewhere, unchanged.
    """
    access = jev_access.resolve_access(
        consent.value,
        key_present=jev_access.key_is_set(os.environ.get(jev_access.KEY_VARIABLE)),
    )
    warning = jev_access.warning(access)
    return None if warning is None else f"jev_access: {jev_access.one_line(warning)}"


def _prompt(args):
    admission = prompts.examination_admission(vars(args))
    if admission:
        return _refusal(admission)
    reads = _PromptReads(None, False, {})
    selected = prompts.recipe_for(args.role, args.task, args.phase)
    previous, diff = _read_handoff_diff(args)
    if (
        isinstance(selected, Built)
        and selected.value.review_subject is not None
        and args.commit is not None
        and not prompts._root_problems(args.repo_root)
    ):
        requested = _review_git(
            args.repo_root,
            ("rev-parse", "--verify", "--end-of-options", args.commit + "^{commit}"),
        )
        if isinstance(requested, Refused):
            _refusal(requested.defects)
            return 1
        reads.named_head = args.commit == "HEAD"
        args.commit = requested.value.strip()
        reads.commit = args.commit
    if (
        isinstance(selected, Built)
        and selected.value.id == "craft.impl-v4"
        and args.slice is not None
        and previous is not None
        and not prompts._root_problems(args.repo_root)
    ):
        changed = _refuse_changed_oracle(args, previous)
        if changed is not None:
            return changed
    template = None
    if isinstance(selected, Built):
        relative = prompts.template_path(selected.value)
        root = _installed_root()
        raw = read_asset(str(root), relative)
        if isinstance(raw, AssetMissing):
            template = UnavailableInput(
                Defect(
                    f"AssetMissing: {raw.path}",
                    raw.reason,
                    "Install the recipe's template beneath the installed nWave root.",
                )
            )
        elif isinstance(raw, AssetUnreadable):
            template = UnavailableInput(raw.defects[0])
        else:
            decoded = decode_utf8(raw, str(root / relative))
            template = (
                UnavailableInput(decoded.defects[0])
                if isinstance(decoded, AssetUnreadable)
                else decoded.value
            )
    loaded = LimitsCatalog.read()
    if isinstance(loaded, Refused):
        return _refusal(loaded.defects)
    limits = loaded.value
    flags = vars(args)
    tiers, tier_defects = _consent_tiers(args, previous)
    if tier_defects:
        return _refusal(tier_defects)
    selected_for_scope = selected.value if isinstance(selected, Built) else None
    declared_review_repo = _declared_entry(tiers, "repository", keys.REVIEW_MAX_ROUNDS)
    declared_review_global = _declared_entry(tiers, "global", keys.REVIEW_MAX_ROUNDS)
    declared_runtime_repo = _declared_entry(tiers, "repository", keys.MODEL_RUNTIME)
    declared_runtime_global = _declared_entry(tiers, "global", keys.MODEL_RUNTIME)
    declared_brief_repo = _declared_brief(tiers, "repository")
    declared_brief_global = _declared_brief(tiers, "global")
    if declared_brief_repo is not None:
        brief, brief_source = declared_brief_repo, "project"
    elif declared_brief_global is not None:
        brief, brief_source = declared_brief_global, "global"
    else:
        brief, brief_source = READABLE_BRIEF_DEFAULT, "built-in default"
    html_pages = pages_enabled(tuple(result for _, result in tiers))
    closing = (
        selected_for_scope is not None
        and selected_for_scope.id in prompts.READABLE_BRIEF_CLOSING_ROLES
    )
    examine_name, examine_source = resolved_examine_level(
        limits.examine,
        _declared_entry(tiers, "repository", keys.EXAMINE_LEVEL),
        _declared_entry(tiers, "global", keys.EXAMINE_LEVEL),
    )
    decision = _bundle_class_decision(
        args, selected_for_scope, tiers, limits, previous, reads
    )
    if isinstance(decision, Refused):
        return _refusal(decision.defects)
    flags = {
        **flags,
        "examine_level": examine_name,
        "examine_level_source": examine_source,
        "limits": limits,
        "review_rounds": prompts.review_rounds_line(
            declared_review_repo, declared_review_global, limits.review
        )
        + ("" if decision.value is None else "\n" + decision.value),
        "model_fact": prompts.model_fact_line(
            args.role, declared_runtime_repo, declared_runtime_global
        ),
        "readable_brief": prompts.readable_brief_line(
            closing and html_pages and bool(brief and brief.get("enabled")),
            brief.get("language") if isinstance(brief, dict) else None,
            brief_source,
        )
        if closing
        else "",
    }
    if args.repo_root is not None:
        # This boundary knows invocation coordinates; renderers use the declared root.
        flags = {
            **flags,
            "repo_root": str(Path(args.repo_root).absolute()),
            "handoff": str(Path(args.handoff).absolute())
            if args.handoff is not None
            else None,
        }
    if flags.get(keys.JEV) is None:
        # Consent comes from a persistent, user-owned tier; with none declared, Jev is authorized.
        flags = {
            **flags,
            keys.JEV: prompts.resolved_jev(
                None,
                _declared_jev(tiers, "repository"),
                _declared_jev(tiers, "global"),
            ),
        }
    prepared = prompts.prepare_prompt(flags, previous, diff, template, args.policy)
    if isinstance(prepared, Refused):
        failure = _refusal(prepared.defects)
        return (
            1
            if any(
                defect.what.startswith(
                    ("InputUnreadable:", "AssetMissing:", "AssetUnreadable:")
                )
                for defect in prepared.defects
            )
            else failure
        )
    if prepared.value.recipe.review_subject is not None:
        asked = _prompt_review_rows(args, prepared.value, previous, reads)
        if isinstance(asked, Refused):
            return _refusal(asked.defects)
        prepared = Built(
            replace(
                prepared.value,
                inputs=replace(
                    prepared.value.inputs,
                    review_rows=frozenset(row.id for row in asked.value.rows),
                ),
            )
        )
    round_now = None
    if prepared.value.recipe.id == "examine.user-v1":
        round_now = _rewalk_round(args.repo_root, args.handoff)
        workspace = _examination_workspace(
            args.repo_root,
            args.handoff,
            prepared.value.inputs.examine_level,
            getattr(args, "owner_decision", None),
        )
        if isinstance(workspace, Refused):
            return _examination_failure(workspace)
        prepared = Built(
            replace(
                prepared.value,
                inputs=replace(
                    prepared.value.inputs,
                    workspace=workspace.value,
                    rewalk=_rewalk_rows(round_now),
                ),
            )
        )
    rendered = prepared.value.build()
    if isinstance(rendered, Refused):
        return _refusal(rendered.defects)
    sys.stdout.write(rendered.value + _rewalk_text(round_now))
    notice = _jev_access_notice(prepared.value.inputs.jev)
    if notice is not None:
        print(notice, file=sys.stderr)
    return 0


def _packet(args):
    admission = packets.examination_admission(vars(args))
    if admission:
        return _refusal(admission)
    previous, diff = _read_handoff_diff(args)
    flags = vars(args)
    prepared = packets.prepare_packet(flags, previous, diff)
    if isinstance(prepared, Refused):
        failure = _refusal(prepared.defects)
        return (
            1
            if any(
                defect.what.startswith("InputUnreadable:")
                for defect in prepared.defects
            )
            else failure
        )
    round_now = None
    if prepared.value.kind is packets.PacketKind.Examine:
        round_now = _rewalk_round(args.repo_root, args.handoff)
        workspace = _examination_workspace(args.repo_root, args.handoff)
        if isinstance(workspace, Refused):
            return _examination_failure(workspace)
        prepared = Built(
            replace(
                prepared.value,
                workspace=workspace.value,
                rewalk=_rewalk_rows(round_now),
            )
        )
    text = prepared.value.build().value
    text += _rewalk_text(round_now)
    if prepared.value.kind is packets.PacketKind.Review:
        asked = _asked_review_rows(args, "candidate", None, previous)
        if isinstance(asked, Refused):
            return _refusal(asked.defects)
        text += _review_round_text(asked.value)
    sys.stdout.write(text)
    if prepared.value.kind in (packets.PacketKind.Review, packets.PacketKind.Examine):
        for line in unverified_packet_lines(args.repo_root, args.handoff, previous):
            sys.stderr.write(line + "\n")
    return 0


def _unverified_oracle_lines(args, scope, kind):
    """The COULD NOT VERIFY lines a craft close or a candidate close prints for each oracle no review compared (t-1133)."""
    if kind == "craft" and args.slice is not None:
        slices = (args.slice,)
    elif kind == "review" and drafts.candidate_scope(scope.key.scope):
        slices = None
    else:
        return ()
    inspected = (
        handoff.inspect_handoff(scope.handoff_bytes)
        if isinstance(scope.handoff_bytes, bytes)
        else None
    )
    return unverified_oracle_lines(args.repo_root, scope.directory, inspected, slices)


def _review_round_text(asked):
    """The round block of a review packet: the rows a reopened review asks, one per line in the prompt's wording; empty on a
    first round, which asks every row the prompt prints and needs no block."""
    if not asked.reopened:
        return ""
    if not asked.rows:
        return "\nREVIEW ROUND ROWS: none; the round asks no printed row.\n"
    return (
        "\nREVIEW ROUND ROWS: the reopened round asks these rows of the candidate, and no other row:\n"
        + "".join(question_line(row) for row in asked.rows)
    )


def _rewalk_round(repo_root, handoff_arg):
    """The re-walk round of the examine prompt or packet (A28), or None when no handoff is named, the checkout is not a
    git worktree, or its commit locations cannot be read: no rounds are kept in that case."""
    if handoff_arg is None or not in_worktree(repo_root, os.environ):
        return None
    located = _commit_locations(repo_root)
    if isinstance(located, Refused):
        return None
    return rewalk_round.read(
        repo_root,
        str(Path(repo_root) / handoff_arg),
        located.value.workspaces,
        rewalk_round.head_commit(repo_root),
    )


def _rewalk_rows(current):
    """The expectation rows the examiner walks: None on a first examination (every row is listed), else the re-walk set."""
    if current is None or not current.previous:
        return None
    return current.plan.rewalk


def _rewalk_text(current):
    """The re-examination block of an examine prompt or packet: the kept answers and the re-walk set; empty otherwise."""
    return "" if current is None else rewalk_round.block(current)


def _examination_workspace(root, handoff, level=None, owner_decision=None):
    """The examine prompt's workspace; its record lives in this checkout's private nwdes directory.

    ``owner_decision`` admits a refused examination: the decision is recorded on the scope before the workspace is made.
    """
    loaded = LimitsCatalog.read()
    if isinstance(loaded, Refused):
        return loaded
    locations = _commit_locations(root)
    if isinstance(locations, Refused):
        return locations
    refused = probe.round_refusal(
        locations.value.workspaces,
        handoff,
        level,
        loaded.value.examine,
        owner_decision,
    )
    if refused is not None:
        return refused
    return probe.materialize(
        root, locations.value.workspaces, handoff, ExamineContext(os.environ)
    )


def _review_subject(tokens):
    """The --subject the review parser binds: its last occurrence, in either spelling."""
    subject = None
    for index, token in enumerate(tokens):
        if token == "--subject" and index + 1 < len(tokens):
            subject = tokens[index + 1]
        elif token.startswith("--subject="):
            subject = token.partition("=")[2]
    return subject


def _slice_required(arguments):
    """True when the probed nwdes command names a slice it requires or owns."""
    argv = list(arguments[1:] if arguments[:1] == ["--"] else arguments)
    tokens = argv[1:]
    if tokens[:1] == ["review"] and _review_subject(tokens) in ("oracle", "slice"):
        return True
    for command in grammar.COMMANDS:
        words = command.name.split()
        if tokens[: len(words)] == words:
            return any(
                argument.flag == "--slice" and argument.meaning.startswith("required;")
                for argument in command.arguments
            )
    return False


def _examination_arguments(args):
    """What an examination action takes after the workspace: the host's approve verb takes its suite and the person's word, the
    others the arguments they were given."""
    if args.examination_action == "approve":
        return [args.suite, args.by]
    return args.arguments


def _not_examined_spelling(argv):
    """Read `examine verdict set --not-examined` as the `--verdict not_examined` it names."""
    if argv[:3] != ["examine", "verdict", "set"] or "--verdict" in argv:
        return argv
    return [
        word
        for token in argv
        for word in (
            ("--verdict", "not_examined") if token == "--not-examined" else (token,)
        )
    ]


def main(argv=None):
    utf8_output_streams()
    grammar_catalog.ensure_bound()
    argv = list(sys.argv[1:] if argv is None else argv)
    verb = argv[0] if argv and not argv[0].startswith("-") else None
    if verb in ("prompt", "packet"):
        retired = grammar.retired(argv)
        if retired:
            return _refusal(tuple(packets.self_gathered(name) for name in retired))
    action = (
        argv[1]
        if len(argv) > 1
        and not argv[1].startswith("-")
        and any(c.verb == verb and c.action is not None for c in grammar.COMMANDS)
        else None
    )
    if verb in drafts.KINDS:
        action = next(
            (
                row.name
                for row in drafts.role_verbs(verb)
                if argv[1 : 1 + len(row.name.split())] == row.name.split()
            ),
            action,
        )
    help_requested = (
        "--help" in argv
        and not (verb == "examine" and action == "probe" and "--" in argv)
    ) or not argv
    loaded_policy = _load_policy() if help_requested and verb in drafts.KINDS else None
    help_result = _help_text(verb, action, loaded_policy)
    if isinstance(help_result, Refused):
        return _refusal(help_result.defects)
    if help_requested:
        sys.stdout.write(help_result.value)
        return 0
    try:
        args = _parser_module.parsers()[0].parse_args(_not_examined_spelling(argv))
    except UsageError as error:
        if error.defects:
            return _refusal(error.defects)
        return _refusal(
            (
                Defect(
                    "PartInvalid: command line",
                    str(error),
                    "Use nwdes --help for the declared invocation grammar.",
                ),
            )
        )
    args.configuration_reads = grammar.configuration_reads(args.verb, action)
    if args.verb == "measure":
        return _measure(args, _parser_module.parsers()[1])
    if not getattr(args, "repo_root", None):
        args.repo_root = str(Path.cwd())
        if args.verb == "lane":
            from nwcore.git.git_run import GitNotRun
            from nwcore.git.invoke import invoke

            common = invoke(
                args.repo_root,
                ("rev-parse", "--path-format=absolute", "--git-common-dir"),
                environment=None,
            )
            if not isinstance(common, GitNotRun) and common.code == 0:
                args.repo_root = str(Path(common.stdout.decode("utf-8").strip()).parent)
    if not getattr(args, "project_root", None):
        args.project_root = args.repo_root
    if args.verb is None:
        sys.stdout.write(grammar.help_text().value)
        return 0
    loaded = _load_policy()
    if isinstance(loaded, Refused):
        return _refusal(loaded.defects)
    args.policy = loaded.value
    if getattr(args, "examination_action", None):
        if any(
            token == "--slice" or token.startswith("--slice=")
            for token in _examination_arguments(args)
        ) and not (
            args.examination_action == "probe" and _slice_required(args.arguments)
        ):
            return _examination_failure(
                checked(
                    None,
                    (
                        Defect(
                            "PartInvalid: --slice",
                            "An EXAMINE judges the complete Feature, never an individual slice.",
                            "Repeat nwdes examine probe or read without --slice.",
                        ),
                    ),
                )
            )
        records = None
        if args.examination_action in ("suite", "approve"):
            located = _commit_locations(args.repo_root)
            if isinstance(located, Refused):
                return _examination_failure(located)
            records = located.value.workspaces
        result = probe.run(
            args.repo_root,
            args.workspace,
            args.examination_action,
            _examination_arguments(args),
            ExamineContext(os.environ, records, sys.stdin.isatty()),
        )
        return _examination_failure(result) if isinstance(result, Refused) else result
    if args.verb == "document" and args.action in ("write", "read", "locate"):
        return _document_content(args)
    handler = find_handler(args.verb, _verb_table())
    if handler is not None:
        return handler(args)
    if getattr(args, "overview", False):
        args.product = True
    args.invocation = handoff.invocation(
        args.verb,
        getattr(args, "action", None),
        vars(args),
        project_root_is_directory=bool(
            args.project_root and Path(args.project_root).is_dir()
        ),
    )
    args.scope = (
        args.invocation.scope.value
        if isinstance(args.invocation.scope, Built)
        else None
    )
    defects = args.invocation.defects
    handler = find_handler(args.verb, _document_table(defects))
    if handler is not None:
        return handler(args)
    return _document(args, _document_ports(args), defects)


def _verb_table():
    """The verbs that run before the document preamble, each bound to its handler; the first row naming a verb runs."""
    return (
        row(drafts.KINDS, _draft_verb),
        row(("adr",), _adr),
        row(("lane",), _lane),
        row(("prompt",), _prompt),
        row(("packet",), _packet),
        row(("commit",), _commit),
    )


def _document_table(defects):
    """The verbs that run after the document preamble; every other verb is the document."""
    return (
        row(("delta",), lambda args: _delta(args, defects)),
        row(("work",), lambda args: _work_set(args, defects)),
    )


def _draft_verb(args):
    from types import SimpleNamespace

    result = drafts.run(
        SimpleNamespace(run_role=_run_role), args.verb, args.role_verb, vars(args)
    )
    return _refusal(result.defects) if isinstance(result, Refused) else result


def _write_role_bytes(root, path, raw):
    confined = check_paths(root, (path,))
    if isinstance(confined, Refused):
        return _refusal(confined.defects)
    result = write_outputs(
        root,
        OutputSet(
            (
                Output(
                    OutputKind.Handoff,
                    path,
                    raw,
                ),
            )
        ),
    )
    if isinstance(result, IOFailure):
        return _role_effect_failure(result)
    return 0


def _run_role(kind, name, supplied):
    verb = next(row for row in drafts.role_verbs(kind) if row.name == name)
    normalized = _role_values(kind, verb, supplied)
    if isinstance(normalized, Refused):
        return _refusal(normalized.defects)
    return _record_role(kind, name, normalized.value)


@dataclass(frozen=True)
class _DraftScope:
    destinations: Destinations
    directory: str
    key: drafts.DraftKey
    path: str
    handoff_bytes: bytes
    rewalk: object = None

    def run_record_path(self) -> str:
        return repository_path(
            Path(self.directory) / LOCATIONS.segment("feature.runs") / self.key.filename
        )


@dataclass(frozen=True)
class _RoleContext:
    args: object
    ports: DocumentPorts
    destinations: Destinations
    review: Built | None


def _record_role(kind, name, values):
    review = None
    if kind == "review":
        review = values.get("review-scope")
        if review is None:
            review = drafts.review_scope(values.get("subject"), values.get("slice"))
        if isinstance(review, Refused):
            return _refusal(review.defects)
    from types import SimpleNamespace

    args = SimpleNamespace(
        **{
            **{option.replace("-", "_"): None for option in grammar.SINGLE_OPTIONS},
            **{key.replace("-", "_"): value for key, value in values.items()},
            "verb": kind if kind in handoff.ROLE_SCHEMAS else "document",
            "action": "revise" if values.get("revise") else "apply",
            "product": False,
            "configuration_reads": role_reads(kind, name),
        }
    )
    args.invocation = handoff.invocation(
        args.verb,
        args.action,
        vars(args),
        project_root_is_directory=bool(
            args.project_root and Path(args.project_root).is_dir()
        ),
    )
    args.scope = (
        args.invocation.scope.value
        if isinstance(args.invocation.scope, Built)
        else None
    )
    if args.invocation.defects:
        return _refusal(args.invocation.defects)
    ports = _document_ports(args)
    resolved = _resolve_destinations(args, ports)
    if isinstance(resolved, Refused):
        return _refusal(resolved.defects)
    context = _RoleContext(args, ports, resolved.value, review)
    if name == "close":
        return _record_close(kind, name, values, context)
    return _record_role_scoped(kind, name, values, context, None)


def _record_role_scoped(kind, name, values, context, close_session):
    args, ports, destinations, review = (
        context.args,
        context.ports,
        context.destinations,
        context.review,
    )
    handoff_path = str(Path(args.repo_root) / destinations.handoff)
    current = (
        close_session.inputs.handoff
        if close_session is not None
        else ports.file(handoff_path)
    )
    if isinstance(current, Missing):
        return _refusal(
            (
                Defect(
                    "MissingFact: " + handoff_path,
                    "This checkout has no handoff for the requested scope.",
                    "Run from the bundle's working directory or pass --repo-root naming the checkout that holds this handoff.",
                ),
            )
        )
    if isinstance(current, Unreadable):
        return _inspection_failure((), (current,))
    directory = repository_path(Path(destinations.handoff).parent)
    key = drafts.DraftKey(
        kind,
        review.value
        if review is not None
        else args.slice
        if kind in ("acceptance", "charter", "craft")
        else None,
    )
    path = repository_path(
        Path(directory).joinpath(*LOCATIONS.segments("feature.drafts")) / key.filename
    )
    scope = _DraftScope(
        destinations,
        directory,
        key,
        path,
        current,
        rewalk=close_session.rewalk if close_session is not None else None,
    )
    if kind == "review" and name == "findings":
        return _read_review_findings(
            args, ports, scope, values["owner"], values["subject"]
        )
    if close_session is not None:
        recorded_scope = _recorded_scope(args.scope, args.slice)
        original_ports = ports
        ports = replace(
            _pinned_ports(ports, close_session.inputs),
            outputs=lambda outputs: _publish_role_close(
                original_ports, outputs, close_session, recorded_scope
            ),
        )
    lock = Path(args.repo_root) / (path + ".lock")
    confined = ports.confinement((path, path + ".lock", path + ".closing"))
    if isinstance(confined, Refused):
        return _refusal(confined.defects)
    try:
        lock.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return _refusal(
            (
                Defect(
                    "PartInvalid: draft locked " + str(lock),
                    "Another recording verb holds this draft's lock.",
                    "If no other session is running, delete "
                    + str(lock)
                    + "; otherwise let it finish before retrying.",
                ),
            )
        )
    except OSError as error:
        return _role_effect_failure(IOFailure((str(lock),), str(error)))
    try:
        os.close(descriptor)
        if name == "abort" and kind == "examine":
            failure = _discard_workspace(args, destinations)
            if failure is not None:
                return failure
        return _record_draft(name, values, args, ports, scope)
    finally:
        try:
            lock.unlink()
        except OSError as error:
            print(
                "WARNING WHAT: Draft lock cleanup failed: "
                + str(lock)
                + "\nWHY: "
                + str(error)
                + "\nHOW: Restore filesystem access and remove the named leftover lock; the command outcome is unchanged.",
                file=sys.stderr,
            )


@dataclass(frozen=True)
class _ReviewDeclared:
    """The review keys the repository and global tiers declare: the basis word, and the rounds each tier declares."""

    basis: str | None
    rounds_repository: int | None
    rounds_global: int | None


@dataclass
class _PromptReads:
    """The git reads one prompt shares, each made once. ``commit`` is the commit its --commit resolved to, which proves
    that git reads the checkout; ``named_head`` says the ref was HEAD, so that commit is the head the round compares
    against; ``records`` holds the committed history of each review record path, read by the first asker."""

    commit: str | None
    named_head: bool
    records: dict


def _review_declared(args):
    """The review keys the tiers declare, read as the other nwdes keys are; a tier that cannot be read refuses."""
    tiers, defects = _consent_tiers(args, None)
    if defects:
        return checked(None, tuple(defects))
    basis = _declared_entry(tiers, "repository", keys.REVIEW_BASIS)
    if basis is None:
        basis = _declared_entry(tiers, "global", keys.REVIEW_BASIS)
    return Built(
        _ReviewDeclared(
            basis,
            _declared_entry(tiers, "repository", keys.REVIEW_MAX_ROUNDS),
            _declared_entry(tiers, "global", keys.REVIEW_MAX_ROUNDS),
        )
    )


def _review_raw(repo_root, record, working, reads=None):
    """The raw review records of a subject: those of its committed history and, when given, the working copy as the raw read
    of that file. A record that cannot be read is refused: a skipped one would move the count or the measurement unseen."""
    # One owner reads the committed versions of the record (t-0860): every git read of the record path is inside it.
    versions = _versions_once(repo_root, record, reads)
    if isinstance(versions, Refused):
        return versions
    records = list(versions.value)
    if isinstance(working, bytes):
        records.append(working)
    elif isinstance(working, Unreadable):
        return checked(
            None,
            (
                Defect(
                    "InputUnreadable: " + record,
                    "The review record cannot be read, so the rounds of this subject cannot be counted.",
                    "Restore read access to the review record and run the command again.",
                ),
            ),
        )
    return Built(tuple(records))


def _committed_record_versions(repo_root, record):
    """The committed versions of a review record, newest first: the one owner of every git read of a record path (t-0860).
    A record outside the checkout has no committed history that git can list (git refuses a path outside the repository),
    so it has no earlier round and no version is read from git: the record file is read as the working copy alone."""
    if not _inside_checkout(record):
        return Built(())
    listed = _review_git(
        repo_root,
        ("log", "--format=%H", "--diff-filter=ACMRT", "--", record),
    )
    if isinstance(listed, Refused):
        return listed
    versions = []
    for sha in listed.value.split():
        shown = _review_git(repo_root, ("show", f"{sha}:{record}"))
        if isinstance(shown, Refused):
            return shown
        versions.append(shown.value.encode("utf-8"))
    return Built(tuple(versions))


def _versions_once(repo_root, record, reads):
    """The committed versions of a review record, read once for one prompt: a second asker of the same record takes the
    first read from ``reads``, so one prompt starts one history read per record."""
    if reads is None:
        return _committed_record_versions(repo_root, record)
    if record not in reads.records:
        reads.records[record] = _committed_record_versions(repo_root, record)
    return reads.records[record]


def _inside_checkout(record):
    """Whether a record path names a place inside the checkout once its ``..`` parts are resolved."""
    path = PurePosixPath(record)
    if path.is_absolute():
        return False
    depth = 0
    for part in path.parts:
        if part == "..":
            depth -= 1
        elif part != ".":
            depth += 1
        if depth < 0:
            return False
    return True


def _review_entries(repo_root, record, working, reads=None):
    """The reviewed commits of a review record: those of its committed history and those of its working copy."""
    raw = _review_raw(repo_root, record, working, reads)
    if isinstance(raw, Refused):
        return raw
    return drafts.round_entries(raw.value)


def _examination_text(args, scope):
    """The examination line of this feature's latest published examination, None when it has none (ADR-CORE-004 A33).

    The verdicts, notes and floor findings are the handoff's published examination; the iteration is the examinations the
    examine rounds record counts. The line is printed beside the review round line; the review record is not read here.
    """
    inspected = handoff.inspect_handoff(scope.handoff_bytes)
    if isinstance(inspected.result, Refused):
        return inspected.result
    published = inspected.result.value
    if not published.examination:
        return Built(None)
    iteration = _examination_iteration(args, scope)
    if isinstance(iteration, Refused):
        return iteration
    rewalk = _examination_rewalk(args, scope)
    if isinstance(rewalk, Refused):
        return rewalk
    outside = dict(published.outside or {})
    if rewalk.value is not None:
        outside["rewalk"] = rewalk.value
    return Built(
        handoff.examination_line(
            published.examination,
            outside,
            published.expectations,
            iteration.value,
            published.facts,
        )
    )


def _examination_rewalk(args, scope):
    """The re-walk history of the feature's examinations, as the examination line reads it (A33, X2 into X3): None when no
    examination is counted, or outside a git worktree where no rounds are kept."""
    if not in_worktree(args.repo_root, os.environ):
        return Built(None)
    locations = _commit_locations(args.repo_root)
    if isinstance(locations, Refused):
        return locations
    state = probe.rounds_state(
        locations.value.workspaces,
        str(Path(args.repo_root) / scope.destinations.handoff),
    )
    if isinstance(state, Refused):
        return state
    record = state.value
    return Built(
        None if record is None else rewalk_round.reader_payload(record.iterations)
    )


def _examination_iteration(args, scope):
    """The iteration of the latest examination: the examinations the rounds record counts, never less than one.

    The rounds record is located from the commit locations and the handoff path alone; the review verb does not declare the
    examine level, so the acceptance context, which reads it, is not read here.
    """
    if not in_worktree(args.repo_root, os.environ):
        return Built(1)
    locations = _commit_locations(args.repo_root)
    if isinstance(locations, Refused):
        return locations
    counted = examine_acceptance.examinations_counted(
        locations.value.workspaces,
        str(Path(args.repo_root) / scope.destinations.handoff),
    )
    if isinstance(counted, Refused):
        return counted
    return Built(max(1, counted.value))


def _review_rounds(args, ports, scope, rejected_commit, declared):
    """The rounds of this subject once this record is published: the reviewed commits of the record in the committed
    history and in the working copy, plus this record's own rejection when a rejected commit is given. Counted before the
    record is replaced."""
    record = scope.run_record_path()
    entries = _review_entries(
        args.repo_root, record, ports.file(str(Path(args.repo_root) / record))
    )
    if isinstance(entries, Refused):
        return entries
    loaded = LimitsCatalog.read()
    if isinstance(loaded, Refused):
        return loaded
    number, source = loaded.value.review.resolve(
        declared.rounds_repository, declared.rounds_global
    )
    own = (
        ()
        if rejected_commit is None
        else (drafts.ReviewedCommit(rejected_commit, "rejected"),)
    )
    return Built(ReviewRounds.of((*entries.value, *own), number, source))


def _bundle_class_decision(args, recipe, tiers, limits, previous, reads=None):  # noqa: PLR0913, PLR0917 - the prompt's shared git reads are the sixth input of the decision
    """The class decision line a reviewer bundle carries, None when it carries none; Refused when the candidate is at the
    review limit and a required decision is missing. Only the review of a subject that counts rounds is concerned."""
    if recipe is None:
        return Built(None)
    if recipe.review_subject in (None, *prompts.COMMITLESS_REVIEW_SUBJECTS):
        if args.class_decision is None:
            return Built(None)
        return checked(
            None,
            (
                Defect(
                    "PartInvalid: --class-decision",
                    "A class decision is asked only for the candidate of a review that counts rounds.",
                    "Use --class-decision with --role nw-software-crafter-reviewer or nw-acceptance-designer-reviewer.",
                ),
            ),
        )
    scope_named = _handoff_scope(previous)
    if args.commit is None or prompts._root_problems(args.repo_root):
        # No commit, or a root that the prompt's own admission refuses: nothing to read, nothing to judge.
        return Built(None)
    if not isinstance(scope_named, (handoff.Feature, handoff.Epic)):
        return Built(None)
    subject = (
        recipe.slice_review_subject
        if args.slice is not None and recipe.slice_review_subject is not None
        else recipe.review_subject
    )
    scope = drafts.review_scope(subject, args.slice)
    if isinstance(scope, Refused):
        # No valid review scope (a slice recipe without its slice): the recipe's own admission refuses this prompt.
        return Built(None)
    resolved = resolve(tuple(result for _, result in tiers), scope_named)
    if isinstance(resolved, Refused):
        return resolved
    # The record lies where the review verbs write it, found from the scope and the configuration, never from where
    # the handoff file happens to be.
    record = repository_path(
        Path(resolved.value.handoff).parent
        / LOCATIONS.segment("feature.runs")
        / drafts.DraftKey("review", scope.value).filename
    )
    root = Path(args.repo_root).resolve()
    entries = _review_entries(
        args.repo_root, record, read_file(str(root / record)), reads
    )
    if isinstance(entries, Refused):
        return entries
    number, source = limits.review.resolve(
        _declared_entry(tiers, "repository", keys.REVIEW_MAX_ROUNDS),
        _declared_entry(tiers, "global", keys.REVIEW_MAX_ROUNDS),
    )
    required = (
        _declared_entry(tiers, "repository", keys.REVIEW_CLASS_DECISION)
        or _declared_entry(tiers, "global", keys.REVIEW_CLASS_DECISION)
        or "required"
    ) != "optional"
    return class_decision_gate.class_decision_line(
        ReviewRounds.of(entries.value, number, source),
        class_decision_gate.is_new_candidate(entries.value, args.commit),
        args.class_decision,
        required,
    )


def _record_draft(name, values, args, ports, scope: _DraftScope):
    kind = scope.key.kind
    path = scope.path
    source = ports.file(str(Path(args.repo_root) / path))
    closing = path + ".closing"
    closing_source = ports.file(str(Path(args.repo_root) / closing))
    if not isinstance(closing_source, Missing) and name != "abort":
        return _refusal(
            (
                Defect(
                    "PartInvalid: draft closing " + path,
                    "A prior close consumed this draft; its publication or cleanup left "
                    + closing
                    + ".",
                    "Do not close it again. Run nwdes "
                    + kind
                    + " abort with the same scope to discard the leftover draft.",
                ),
            )
        )
    if isinstance(source, Unreadable):
        return _inspection_failure((), (source,))
    if (
        isinstance(source, Missing)
        and isinstance(closing_source, Missing)
        and name == "abort"
    ):
        return _refusal(
            (
                Defect(
                    "PartInvalid: no open draft " + path,
                    "This kind and scope have no open draft.",
                    "The first add, set or remove verb of nwdes "
                    + kind
                    + " creates its draft; record a value first.",
                ),
            )
        )
    if name == "abort":
        paths = tuple(
            candidate
            for candidate, content in ((path, source), (closing, closing_source))
            if not isinstance(content, Missing)
        )
        removed = remove_paths(args.repo_root, paths)
        if isinstance(removed, IOFailure):
            return _role_effect_failure(removed)
        print("ABORTED", kind)
        return 0
    if isinstance(source, bytes) and name != "open":
        loaded = handoff.parse_json(source, "draft")
        if isinstance(loaded, Refused):
            return _refusal(loaded.defects)
        draft = loaded.value
    else:
        draft = drafts.empty(kind)
    before = draft
    if kind == "review" and name == "answer set":
        problems = _answer_problems(args, ports, scope, values)
        if problems:
            return _refusal(problems)
    evidence = None
    if drafts.needs_review_evidence(kind, name):
        files = None
        slice_id = drafts.oracle_slice(scope.key.scope)
        if slice_id is not None:
            approved = _oracle_files(
                ports,
                args.repo_root,
                handoff.inspect_handoff(scope.handoff_bytes),
                slice_id,
            )
            if isinstance(approved, Refused):
                _refusal(approved.defects)
                return 1
            files = approved.value
        judged = _judged_paths(args.repo_root, scope)
        if isinstance(judged, Refused):
            _refusal(judged.defects)
            return 1
        observed = _review_evidence(
            args.repo_root, scope.directory, judged.value, files
        )
        if isinstance(observed, Refused):
            _refusal(observed.defects)
            return 1
        evidence = observed.value
        derived = None
        if kind == "review" and name == "close":
            rows = _scope_round_rows(
                args, ports, scope, values["subject"], evidence.commit
            )
            if isinstance(rows, Refused):
                return _refusal(rows.defects)
            verdict = _review_verdict(scope, draft, values["subject"], rows.value.rows)
            if isinstance(verdict, Refused):
                return _refusal(verdict.defects)
            derived = verdict.value
            values = {**values, "outcome": verdict_outcome(derived).value}
        approved_slice = drafts.oracle_slice(scope.key.scope)
        if (
            name == "close"
            and values["outcome"] == "accepted"
            and approved_slice is not None
        ):
            approval = _approval_identities(args, scope, approved_slice, files)
            if isinstance(approval, Refused):
                _refusal(approval.defects)
                return 1
            if approval.value is not None:
                evidence = replace(evidence, approval=approval.value)
    if name == "open" and kind in ("craft", "review"):
        record_path = scope.run_record_path()
        confined = ports.confinement((record_path,))
        if isinstance(confined, Refused):
            return _refusal(confined.defects)
        current = ports.file(str(Path(args.repo_root) / record_path))
        if isinstance(current, Unreadable):
            return _inspection_failure((), (current,))
        if isinstance(current, bytes):
            parsed = handoff.parse_json(current, "run record")
            if isinstance(parsed, Refused):
                return _refusal(parsed.defects)
            draft = drafts.seed(parsed.value, kind)
            if isinstance(draft, Refused):
                return _refusal(draft.defects)
    elif name == "open":
        inspected = handoff.inspect_handoff(scope.handoff_bytes)
        if isinstance(inspected.result, Refused):
            return _refusal(inspected.result.defects)
        adr_bodies = EMPTY
        if kind == "design" and (inspected.result.value.design or {}).get("adrs"):
            register = ports.register(scope.destinations.adr_directory)
            if isinstance(register, Unreadable):
                return _inspection_failure((), (register,))
            if isinstance(register, Refused):
                return _refusal(register.defects)
            adr_bodies = Record(
                (entry.key.text, entry.body) for entry in register.value
            )
        draft = drafts.seed(
            inspected.result.value, kind, args.slice, adr_bodies=adr_bodies
        )
    elif name == "close":
        if (
            kind == "review"
            and drafts.candidate_scope(scope.key.scope)
            and values["outcome"] != "rejected"
        ):
            refused = _refuse_committed_oracles(args, ports, scope)
            if refused is None:
                refused = _refuse_live_identities(args, scope)
            if refused is not None:
                return refused
        declared = _review_declared(args) if kind == "review" else None
        if isinstance(declared, Refused):
            return _refusal(declared.defects)
        reviewed = (
            drafts.review_record(
                draft,
                evidence,
                values["outcome"],
                values["diagnostic"],
                basis=drafts.BasisInput(
                    values.get("basis"),
                    declared.value.basis != "optional",
                    opt_out_sentence(keys.REVIEW_BASIS),
                ),
            )
            if kind == "review"
            else None
        )
        if isinstance(reviewed, Refused):
            return _refusal(reviewed.defects)
        rounds = None
        round_text = None
        examination_text = None
        if kind == "review":
            rounds = _review_rounds(
                args,
                ports,
                scope,
                evidence.commit if values["outcome"] == "rejected" else None,
                declared.value,
            )
            if isinstance(rounds, Refused):
                return _refusal(rounds.defects)
            working = ports.file(str(Path(args.repo_root) / scope.run_record_path()))
            raw = _review_raw(
                args.repo_root,
                scope.run_record_path(),
                drafts.without_answers(working)
                if isinstance(working, bytes)
                else working,
            )
            if isinstance(raw, Refused):
                return _refusal(raw.defects)
            round_text = drafts.round_line(
                (*raw.value, drafts.record_bytes(reviewed.value)),
                rounds.value.limit,
                rounds.value.source,
            )
            examination = _examination_text(args, scope)
            if isinstance(examination, Refused):
                return _refusal(examination.defects)
            examination_text = examination.value
        owner_notice = ""
        paradigm = None
        if kind == "review" and values["outcome"] == "rejected":
            inspected = handoff.inspect_handoff(scope.handoff_bytes)
            if isinstance(inspected.result, Refused):
                return _refusal(inspected.result.defects)
            paradigm = (inspected.result.value.design or EMPTY).get("paradigm")
        if kind == "examine" and values["outcome"] != "accepted":
            inspected = handoff.inspect_handoff(scope.handoff_bytes)
            if isinstance(inspected.result, Refused):
                return _refusal(inspected.result.defects)
            return _refusal(
                (
                    handoff.examination_close_refusal(
                        draft,
                        values["outcome"],
                        values["diagnostic"],
                        _scope_flag(args),
                        inspected.result.value.expectations,
                    ),
                )
            )
        if (
            kind == "examine"
            and values["outcome"] == "accepted"
            and scope.rewalk is not None
            and scope.rewalk.plan.kept
        ):
            draft = drafts.carry_kept(
                draft, scope.rewalk.plan.kept, scope.rewalk.previous
            )
        raw = drafts.envelope_bytes(draft, values["outcome"], values["diagnostic"])
        publishing = (
            replace(
                ports,
                outputs=lambda outputs: _publish_draft(
                    kind, args.repo_root, path, ports, outputs
                ),
            )
            if isinstance(source, bytes)
            else ports
        )
        if kind in ("craft", "review"):
            record = (
                reviewed.value
                if reviewed is not None
                else freeze(
                    {
                        **draft,
                        "outcome": values["outcome"],
                        "diagnostic": values["diagnostic"],
                        **(
                            {
                                "blocked_by": values.get("blocked-by"),
                                "slice": args.slice,
                            }
                            if kind == "craft"
                            else {}
                        ),
                    }
                )
            )
            if kind == "review" and values["outcome"] == "rejected":
                flags = shlex.join(
                    (
                        "--subject",
                        values["subject"],
                        *(("--slice", args.slice) if args.slice else ()),
                        *(("--feature", args.feature) if args.feature else ()),
                        *(("--epic", args.epic) if args.epic else ()),
                    )
                )
                owner_notice = drafts.owner_lines(
                    review_findings(record, printed_rows(values["subject"])),
                    paradigm,
                    flags,
                )
            result = _emit(
                publishing,
                OutputSet(
                    (
                        Output(
                            OutputKind.Handoff,
                            scope.run_record_path(),
                            drafts.record_bytes(record),
                        ),
                    )
                ),
            )
        else:
            result = _document(args, publishing, raw=raw, existing=scope.handoff_bytes)
        if result:
            return result
        print("RECORDED", kind)
        if kind == "review":
            print("DERIVED " + values["outcome"] + " from the answers of this review")
            if isinstance(derived, DerivedAccepted):
                for answer in derived.satisfied:
                    print("SATISFIED " + answer.question + " yes at " + answer.locator)
            for question in getattr(derived, "unverified", ()):
                print(
                    "UNVERIFIED "
                    + question
                    + " not-judged (blocks nothing, never a yes)"
                )
        if round_text is not None:
            print(round_text)
        if examination_text is not None:
            print(examination_text)
        if owner_notice:
            print(owner_notice)
        for line in _unverified_oracle_lines(args, scope, kind):
            print(line, file=sys.stderr)
        return 0
    else:
        previous = None
        if kind == "product":
            inspected = handoff.inspect_handoff(scope.handoff_bytes)
            previous = handoff._invocation_source(inspected, args.scope)
        # A design edit reads the published design only to tell a release of a published ADR from a plain removal.
        published = previous
        if (
            kind == "design"
            and name == "adr remove"
            and scope.handoff_bytes is not None
        ):
            published = handoff._invocation_source(
                handoff.inspect_handoff(scope.handoff_bytes), args.scope
            )
        edit = drafts.prepare_edit(
            kind, name, values, previous=previous, policy=args.policy
        )
        if isinstance(edit, Refused):
            return _refusal(edit.defects)
        if evidence is not None:
            edit = drafts.stamp_review(edit, evidence)
        if kind == "expectations":
            edit = drafts.stamp_waiver(edit, RatifiedAt(int(time.time())).text)
            refused = _waiver_acceptance_gate(args, scope, edit)
            if refused is not None:
                return refused
        draft = drafts.apply_edit(draft, edit, previous=published)
        if isinstance(draft, Refused):
            return _refusal(draft.defects)
    result = _write_role_bytes(args.repo_root, path, drafts.draft_bytes(draft))
    if result == 0:
        identity = drafts.issued(kind, name, before, draft)
        print("RECORDED", kind, name, *((identity,) if identity is not None else ()))
    return result


def _review_evidence(root, directory, judged, files=None):
    head = _review_git(root, ("rev-parse", "--verify", "HEAD^{commit}"))
    status = _review_git(
        root, ("status", "--porcelain", "-z", "--untracked-files=all", "--no-renames")
    )
    problems = tuple(
        defect
        for result in (head, status)
        if isinstance(result, Refused)
        for defect in result.defects
    )
    if problems:
        return checked(None, problems)
    return Built(
        drafts.review_evidence(
            head.value.strip(),
            _status_entries(status.value),
            directory,
            judged,
            files,
            digest=content_digest,
        )
    )


def _read_review_findings(args, ports, scope, owner, subject):
    path = scope.run_record_path()
    confined = ports.confinement((path,))
    if isinstance(confined, Refused):
        return _refusal(confined.defects)
    raw = ports.file(str(Path(args.repo_root) / path))
    if isinstance(raw, Missing):
        return _refusal(
            (
                Defect(
                    "MissingFact: " + path,
                    "No review record has been published for this subject and slice.",
                    "Record the review and publish it with nwdes review close before reading findings.",
                ),
            )
        )
    if isinstance(raw, Unreadable):
        return _inspection_failure((), (raw,))
    record = handoff.parse_json(raw, "review record")
    if isinstance(record, Refused):
        return _refusal(record.defects)
    sys.stdout.write(
        drafts.owner_findings(
            review_findings(record.value, printed_rows(subject)),
            owner,
        )
    )
    return 0


def _publish_draft(kind, root, path, ports, outputs):
    draft = Path(root) / path
    closing = path + ".closing"
    consumed = Path(root) / closing
    try:
        draft.rename(consumed)
    except OSError as error:
        return IOFailure((path,), str(error))
    result = ports.outputs(outputs)
    if isinstance(result, IOFailure):
        try:
            consumed.rename(draft)
        except OSError as error:
            return IOFailure(
                (*result.unwritten, closing),
                result.reason
                + "; restoring the unpublished draft failed: "
                + str(error),
            )
        return result
    removed = remove_paths(root, (closing,))
    if isinstance(removed, IOFailure):
        print(
            "WARNING WHAT: Published draft cleanup failed: "
            + closing
            + "\nWHY: "
            + removed.reason
            + "\nHOW: Publication succeeded and this draft cannot be closed again. Restore filesystem access and use nwdes "
            + kind
            + " abort with the same scope to remove the leftover draft.",
            file=sys.stderr,
        )
    return result


@dataclass(frozen=True)
class _CloseSession:
    locations: CommitLocations
    head: str
    role: commits.Role
    inputs: _RoleInputs
    rewalk: object = None


def _record_close(kind, name, values, context):
    args = context.args
    if not in_worktree(args.repo_root, os.environ):
        return _reported_close(
            kind,
            values,
            context,
            _record_role_scoped(kind, name, values, context, None),
        )
    actor = commits.recording_role(kind, values.get("subject"), values.get("role"))
    if isinstance(actor, Refused):
        return _commit_failure(actor)
    locations = _commit_locations(args.repo_root)
    if isinstance(locations, Refused):
        return _commit_failure(locations)
    guard = (
        _commit_lock(locations.value)
        if commits.authority_kind(kind)
        else nullcontext(Built(locations.value))
    )
    with guard as locked:
        if isinstance(locked, Refused):
            return _commit_failure(locked)
        head = _commit_git(args.repo_root, ("rev-parse", "--verify", "HEAD^{commit}"))
        if isinstance(head, Refused):
            return _commit_failure(head)
        rewalk_now = None
        if kind == "examine":
            current_head = head.value.decode("ascii").strip()
            recorded = probe.stale_candidates(
                locations.value.workspaces,
                str(Path(args.repo_root) / context.destinations.handoff),
                current_head,
            )
            if recorded:
                return _refusal((_stale_candidate(recorded[0], current_head),))
            rounds = probe.rounds_state(
                locations.value.workspaces,
                str(Path(args.repo_root) / context.destinations.handoff),
            )
            if isinstance(rounds, Refused):
                return _refusal(rounds.defects)
            rewalk_now = rewalk_round.read(
                args.repo_root,
                str(Path(args.repo_root) / context.destinations.handoff),
                locations.value.workspaces,
                current_head,
            )
        result = _record_role_scoped(
            kind,
            name,
            values,
            context,
            _CloseSession(
                locations.value,
                head.value.decode("ascii").strip(),
                actor.value,
                _read_inputs(context.ports, args.repo_root, context.destinations),
                rewalk=rewalk_now,
            ),
        )
        if result == 0 and kind == "examine":
            handoff = str(Path(args.repo_root) / context.destinations.handoff)
            _retire_workspaces(args.repo_root, locations.value, handoff)
            outcome, counts = _published_decision(handoff)
            examine, level = _examine_limits(args, context.destinations)
            history = (
                None
                if rewalk_now is None
                else rewalk_round.entry(
                    rewalk_now,
                    current_head,
                    outcome,
                    rewalk_round.published_examination(handoff),
                )
            )
            counted = probe.record_examination(
                locations.value.workspaces,
                handoff,
                (outcome, counts),
                limits=None if examine is None else (examine, level),
                iteration=history,
            )
            if isinstance(counted, Refused):
                return _refusal(counted.defects)
            state = probe.rounds_state(locations.value.workspaces, handoff)
            escalated = not isinstance(state, Refused) and (
                state.value is not None and state.value.last == "escalated"
            )
            if escalated:
                print("escalated")
        return _reported_close(kind, values, context, result)
