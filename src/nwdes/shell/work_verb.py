"""The work verb of the nwdes shell: work set, which publishes the work record and refreshes the receipt it holds."""

import os
from dataclasses import replace

from nwcore.adapters.git_query import in_worktree
from nwcore.application.flow.publish import publish_outputs_and_receipt
from nwcore.domain.receipt.generated_digests import generated_digests
from nwcore.domain.receipt.refresh_receipt import refresh_receipt
from nwcore.result.outcome import Refused
from nwdes import commits
from nwdes.shell.commit_verb import _read_close_receipts, _receipt_digests
from nwdes.shell.document_verb import _document
from nwdes.shell.receipt_contract import receipt_contract
from nwdes.shell.verb_support import (
    _commit_failure,
    _commit_locations,
    _commit_lock,
    _document_ports,
    _outputs_port,
    _pinned_ports,
    _published_result,
    _read_inputs,
    _receipt_store,
    _recorded_scope,
    _resolve_destinations,
)


def _work_set(args, defects):
    ports = _document_ports(args)
    if defects or args.scope is None or not in_worktree(args.repo_root, os.environ):
        return _document(args, ports, defects)
    resolved = _resolve_destinations(args, ports)
    if isinstance(resolved, Refused):
        return _document(args, ports, defects)
    located = _commit_locations(args.repo_root)
    if isinstance(located, Refused):
        return _commit_failure(located)
    locations = located.value
    with _commit_lock(locations) as locked:
        if isinstance(locked, Refused):
            return _commit_failure(locked)
        handoff_path = resolved.value.handoff
        inputs = _read_inputs(ports, args.repo_root, resolved.value)
        receipts = _read_close_receipts(locations)
        current = _receipt_digests(
            args.repo_root, receipts, handoff_path, inputs.handoff
        )
        scope = _recorded_scope(args.scope, args.invocation.values["slice"])
        receipt = next(
            (
                receipt
                for receipt in receipts
                if commits.is_own_matching_receipt(
                    receipt, commits.Role.ProductOwner, scope, current
                )
                and handoff_path in receipt.entries
            ),
            None,
        )
        rendering = _pinned_ports(ports, inputs)
        publishing = (
            replace(
                rendering,
                outputs=lambda outputs: _publish_work(
                    ports, outputs, locations, receipt
                ),
            )
            if receipt is not None
            else rendering
        )
        return _document(args, publishing, defects, existing=inputs.handoff)


def _publish_work(ports, outputs, locations, receipt):
    outcome = publish_outputs_and_receipt(
        _outputs_port(ports),
        _receipt_store(locations),
        receipt_contract().layout,
        outputs,
        lambda written: refresh_receipt(receipt, generated_digests(written)),
    )
    return _published_result(outcome)
