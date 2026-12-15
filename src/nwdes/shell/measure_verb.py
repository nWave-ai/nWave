"""The measure verb of the nwdes shell: reports the measurement of host sessions or of requests, read from the files the caller names."""

import re
import sys
from functools import partial
from pathlib import Path

from nwcore.cli.usage_error import UsageError
from nwcore.record.freeze import freeze
from nwcore.result.outcome import Built, Refused
from nwdes import drafts, grammar, handoff
from nwdes.destinations import resolve
from nwdes.projection import layout
from nwdes.shell.verb_support import _document_ports, _refusal, _role_values
from nwmeasure import host_sessions, measurement


def _measure_values(argv, replay_parser):
    """Decode native argv with the same parser as the producing CLI, without effects."""
    try:
        args = replay_parser.parse_args(list(argv))
    except (UsageError, ValueError, TypeError):
        return None
    if args.verb in drafts.KINDS:
        verb = next(
            row for row in drafts.role_verbs(args.verb) if row.name == args.role_verb
        )
        result = _role_values(args.verb, verb, vars(args))
        if isinstance(result, Refused):
            return None
        if args.verb == "review" and isinstance(args.review_scope.value, drafts.Legacy):
            return freeze({**result.value, "subject": "legacy"})
        return result.value
    return freeze({name.replace("_", "-"): value for name, value in vars(args).items()})


def _measure(args, replay_parser):
    repeated = tuple(
        name
        for name in grammar.MEASURE_OPTIONS
        if len(getattr(args, name.replace("-", "_")) or ()) > 1
    )
    supplied = {
        name
        for name in grammar.MEASURE_OPTIONS
        if getattr(args, name.replace("-", "_"))
    }
    for name in grammar.MEASURE_OPTIONS:
        values = getattr(args, name.replace("-", "_"))
        setattr(args, name.replace("-", "_"), values[0] if values else None)
    sources = supplied & {"requests", "host-sessions"}
    host_only = set(grammar.MEASURE_OPTIONS) - {
        "requests",
        "host-sessions",
        "objective-minutes",
    }
    if (
        repeated
        or len(sources) != 1
        or ("requests" in supplied and supplied & host_only)
        or (args.feature and args.epic)
    ):
        return _refusal(
            (
                measurement.invalid(
                    "command line",
                    "Choose exactly one source, no repeated flags, and use candidate, rework and roots only with host sessions.",
                ),
            )
        )
    if args.objective_minutes is not None:
        if (
            not re.fullmatch(r"[0-9]+", args.objective_minutes)
            or int(args.objective_minutes) <= 0
        ):
            return _refusal(
                (
                    measurement.invalid(
                        "--objective-minutes",
                        "The objective must be a positive integer.",
                    ),
                )
            )
        args.objective_minutes = int(args.objective_minutes)
    if args.requests:
        read = host_sessions.read_named(args.requests, "--requests")
        if isinstance(read, Refused):
            code = _refusal(read.defects)
            return (
                1
                if any(d.what.startswith("InputUnreadable:") for d in read.defects)
                else code
            )
        result = measurement.report_from_requests(
            read.value, args.requests, args.objective_minutes
        )
        if isinstance(result, Refused):
            code = _refusal(result.defects)
            return (
                1
                if any(d.what.startswith("InputUnreadable:") for d in result.defects)
                else code
            )
        sys.stdout.write(measurement.render(result.value))
        return 0
    tree = host_sessions.read_tree(args.host_sessions)
    if isinstance(tree, Refused):
        causes = (
            "root session "
            + args.host_sessions
            + " "
            + "; ".join(d.what + " " + d.why for d in tree.defects),
        )
        sys.stdout.write(
            measurement.render(
                measurement.unavailable_report(
                    causes, args.objective_minutes, root=True
                )
            )
        )
        return 0
    context = measurement.session_occurrences(
        tree.value, partial(_measure_values, replay_parser=replay_parser)
    )
    args.repo_root = args.repo_root or str(Path.cwd())
    args.project_root = args.project_root or args.repo_root
    evidence = []
    if not args.feature and not args.epic:
        scopes = {
            (key, o.values[key])
            for o in context
            if o.values
            for key in ("feature", "epic")
            if o.values.get(key)
        }
        if len(scopes) == 1:
            key, value = next(iter(scopes))
            setattr(args, key, value)
    call = handoff.invocation(
        "document",
        None,
        vars(args),
        project_root_is_directory=Path(args.project_root).is_dir(),
    )
    path = ""
    if call.defects:
        evidence.extend(d.what + " " + d.why for d in call.defects)
    else:
        ports = _document_ports(args)
        scope = call.scope.value
        resolved = resolve(
            tuple(
                ports.configuration(tier, scope)
                for tier in ("global", "repository", scope.kind.lower())
            ),
            scope,
        )
        if isinstance(resolved, Refused):
            evidence.extend(d.what + " " + d.why for d in resolved.defects)
        else:
            path = resolved.value.handoff
    history, failures = (
        host_sessions.read_history(args.repo_root, args.candidate, path, context)
        if path
        else (None, ("unresolved handoff destination",))
    )
    evidence.extend(failures)
    rework = host_sessions.read_named(args.rework, "--rework") if args.rework else None
    rework_cause = (
        "; ".join(d.what + " " + d.why for d in rework.defects)
        if isinstance(rework, Refused)
        else None
    )
    result = measurement.report_from_sessions(
        tree.value,
        rework.value if isinstance(rework, Built) else None,
        args.rework,
        args.objective_minutes,
        evidence=measurement.SessionEvidence(
            history=history,
            handoff_path=path,
            parse_values=partial(_measure_values, replay_parser=replay_parser),
            causes=tuple(evidence),
            rework_cause=rework_cause,
        ),
        rules=layout.flow().rules,
    )
    sys.stdout.write(measurement.render(result.value))
    return 0
