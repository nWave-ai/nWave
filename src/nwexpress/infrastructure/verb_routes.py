"""The route rows of nwexpress's verbs: each stage names the verbs it runs and binds each to the handler that runs it.

The stages are: the record special route, the verbs that need no workspace, the verbs that create the workspace or read a
request into it, and the verbs that read or record in an initialized workspace. The route shape and the order of the stages
belong to nwcore's verb runner; the bindings to the handlers belong to this tool. The engine modules a stage needs are
imported inside the function that runs it, so importing the command adapter loads none of them (the import structure law).
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.domain.flow.verb_route import row


if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from typing import Any

    from nwcore.domain.flow.verb_route import Row
    from nwexpress.domain.kit_status_report import KitStatusReport
    from nwexpress.infrastructure.cli import Cli
    from nwexpress.infrastructure.run_identity import RunIdentity
    from nwexpress.infrastructure.workspace_entry import WorkspaceEntry


def special_route(cli: Cli, argv: Sequence[str]) -> Callable[[], int] | None:
    """The record command answers before the parser reads its arguments: its help, or the recording of its step."""
    if argv[:1] != ["record"]:
        return None
    from nwexpress.infrastructure.declared_tiers import size_rules_declared

    def size_rules_for(root: Path):
        return size_rules_declared(root, cli._home)

    if any(token in ("--help", "-h") for token in argv[1:]):
        from nwexpress.application.record_help import run_record_help
        from nwexpress.application.step_text import describe_step, step_params

        return lambda: run_record_help(
            argv[1:],
            describe_step,
            step_params,
            cli._skills_in_effect,
            cli._help_workspace,
            size_rules_for,
        )
    from nwexpress.application.record_command import run_record

    return lambda: run_record(cli, argv[1:], size_rules_for)


def early_rows(cli: Cli) -> Sequence[Row]:
    """The verbs that need no workspace, each run with the parsed arguments. The adapter that runs a verb prints its lines."""
    from nwexpress.infrastructure.kit_status_reader import read_kit_status
    from nwexpress.infrastructure.request_sentences_reader import (
        read_request_sentences,
    )

    return (
        row(
            ("sentences",),
            lambda a: _print_lines(
                read_request_sentences(a.file, cli._how).to_values(), 0
            ),
        ),
        row(
            ("kit",),
            lambda a: _print_report(
                read_kit_status(
                    cli._installed,
                    cli._checkout,
                    cli._skills_default,
                    cli._home,
                    cli._how,
                )
            ),
        ),
        row(("lane",), cli._lane),
    )


def _print_report(report: KitStatusReport) -> int:
    return _print_lines(report.lines, report.exit_status)


def _print_lines(lines: Sequence[str], exit_status: int) -> int:
    """Prints each line on the standard output, in order, and returns the exit status of the verb."""
    for line in lines:
        print(line)
    return exit_status


def setup_rows(cli: Cli, identity: RunIdentity) -> Sequence[Row]:
    """The verbs that create the workspace or read a request into it, before the workspace is checked."""
    from nwexpress.application.init_command import run_init
    from nwexpress.infrastructure.request_verb import run_request

    return (
        row(
            ("init",),
            lambda a: run_init(cli, a.schema, identity, a.base, a.mode, a.skills),
        ),
        row(("request",), lambda a: run_request(cli, a, identity)),
    )


def workspace_rows(cli: Cli, state: WorkspaceEntry) -> Sequence[Row]:
    """The verbs that read or record in an initialized workspace."""
    from nwexpress.application.brief_command import run_brief
    from nwexpress.application.prompt_command import run_prompt
    from nwexpress.application.replay_command import run_replay
    from nwexpress.infrastructure.answer_verb import run_answer
    from nwexpress.infrastructure.next_verb import run_next
    from nwexpress.infrastructure.size_verb import run_size
    from nwexpress.infrastructure.slice_verb import run_slice
    from nwexpress.infrastructure.status_verb import run_status

    workspace, workflow, journal, identity = (
        state.workspace,
        state.workflow,
        state.journal,
        state.identity,
    )
    return (
        row(
            ("replay",),
            _guarded(
                cli,
                identity,
                "replay",
                lambda a: run_replay(cli, workspace, a.root, workflow, journal),
            ),
        ),
        row(
            ("prompt",),
            _guarded(
                cli,
                identity,
                "prompt",
                lambda a: run_prompt(cli, a, workspace, workflow),
            ),
        ),
        row(
            ("packet", "review"),
            _guarded(
                cli, identity, "packet", lambda a: cli._review(a, workspace, workflow)
            ),
        ),
        row(("work",), lambda a: run_size(cli, a, workspace, workflow)),
        row(("slice",), lambda a: run_slice(cli, a, workspace, workflow)),
        row(("answer",), lambda a: run_answer(cli, a, workspace, workflow)),
        row(
            ("next",),
            lambda a: run_next(cli, state, a.request),
        ),
        row(
            ("status",),
            lambda a: run_status(
                cli,
                state,
                Path(a.root).resolve() if a.root else Path.cwd(),
            ),
        ),
        row(
            ("document",),
            lambda a: run_brief(
                a,
                workspace,
                workflow,
                journal,
                cli._home,
                None
                if (size := cli._declared_size(workflow, workspace)) is None
                else str(size),
                identity.locations,
                cli._review_log,
            ),
        ),
    )


def _guarded(
    cli: Cli, identity: RunIdentity, command: str, run: Callable[[Any], int]
) -> Callable[[Any], int]:
    """The verb's handler behind the lane admission: a guarded verb runs only in its lane's own worktree, so it is admitted
    before the handler reads or writes anything."""

    def admitted(arguments: Any) -> int:
        cli.admit_lane(identity, command)
        return run(arguments)

    return admitted
