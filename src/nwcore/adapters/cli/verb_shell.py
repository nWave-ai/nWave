"""The verb shell: builds the argument parser of a tool from its declared tree, runs one call through the verb runner, and holds
the effects of a call's end: the refusal print and the exit code.

A parser option is passed only when the declared value is given, so the parser a tree builds is the parser its tool would
have built by hand: the same options, in the same order, with the same help.
"""

from __future__ import annotations

import argparse
import sys
from typing import TYPE_CHECKING, Any

from nwcore.application.flow.run_verb import run_verb
from nwcore.cli.exit_codes import exit_code_of_refusal
from nwcore.cli.refusal import refusal_text
from nwcore.domain.flow.verb_request import (
    BindRequest,
    CallRequest,
    EnterRequest,
    FallbackRequest,
    InvokeRequest,
    ParseRequest,
    PrintRequest,
    RowsRequest,
    SpecialRequest,
)


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwcore.domain.command_spec.argument_spec import ArgumentSpec
    from nwcore.domain.command_spec.command_spec import CommandSpec
    from nwcore.domain.command_spec.subcommand_group import SubcommandGroup
    from nwcore.domain.flow.reported_refusal import ReportedRefusal
    from nwcore.domain.flow.verb_request import VerbRequest
    from nwcore.ports.verb_core_port import VerbCorePort


def build_parser(
    parser_class: type[argparse.ArgumentParser],
    prog: str,
    description: str,
    commands: SubcommandGroup,
) -> argparse.ArgumentParser:
    """The parser of a tool: its program name and description, and its top-level commands. The parser class is the tool's own,
    so a usage error refuses the way the tool refuses, and the sub-parsers are made from the same class."""
    parser = parser_class(prog=prog, description=description)
    _add_group(parser, commands)
    return parser


def _add_group(parent: argparse.ArgumentParser, group: SubcommandGroup) -> None:
    subparsers = parent.add_subparsers(
        dest=group.dest, required=True, metavar=group.metavar
    )
    for command in group.commands:
        child = subparsers.add_parser(command.name, **_parser_options(command))
        for argument in command.arguments:
            child.add_argument(*argument.flags, **_argument_options(argument))
        if command.subcommands is not None:
            _add_group(child, command.subcommands)


def _parser_options(command: CommandSpec) -> dict[str, Any]:
    options: dict[str, Any] = {}
    if command.help is not None:
        options["help"] = command.help
    if command.description is not None:
        options["description"] = command.description
    if command.raw_description:
        options["formatter_class"] = argparse.RawDescriptionHelpFormatter
    return options


def _argument_options(argument: ArgumentSpec) -> dict[str, Any]:
    names = {
        "help": argument.help,
        "required": argument.required or None,
        "default": argument.default,
        "choices": argument.choices,
        "action": argument.action,
        "type": argument.value_type,
        "metavar": argument.metavar,
    }
    return {name: value for name, value in names.items() if value is not None}


def write_refusal(report: ReportedRefusal) -> None:
    """Prints one refusal to the error stream as WHAT, WHY and HOW, its opt-out line when it has one. The one printer of the
    shell: a call's end and a handler that reports several refusals both print through it."""
    sys.stderr.write(
        refusal_text(
            report.what,
            report.why,
            report.how,
            opt_out=report.opt_out,
            flatten_lines=True,
            refusal_id=report.refusal_id,
        )
    )


def run_call(argv: Sequence[str], port: VerbCorePort) -> int:
    """One call of the tool: the runner decides its steps and the shell performs each one, so the exit code of the call is
    the runner's. A refusal raised by a step is printed as WHAT, WHY and HOW, and turned into its exit code."""
    try:
        return _perform_all(argv, port)
    except (
        Exception
    ) as error:  # the last line of defence: report the failure, never hide it
        report = port.refusal_report(error)
        write_refusal(report)
        return exit_code_of_refusal(report.refusal_id)


def _perform_all(argv: Sequence[str], port: VerbCorePort) -> int:
    steps = run_verb(argv)
    request = next(steps)
    while True:
        answer = _perform(request, port)
        try:
            request = steps.send(answer)
        except StopIteration as finished:
            return int(finished.value)


def _perform(request: VerbRequest, port: VerbCorePort) -> object:
    """The answer to one request of the runner: the port answers the questions of the tool, and the shell itself prints the
    text of a call and runs a handler or a thunk the call names."""
    match request:
        case ParseRequest(argv=argv):
            return port.parse(argv)
        case SpecialRequest(argv=argv):
            return port.special_route(argv)
        case BindRequest(arguments=arguments):
            return port.bind_run(arguments)
        case RowsRequest(stage=stage, context=context):
            return port.rows(stage, context)
        case EnterRequest(identity=identity, arguments=arguments):
            return port.enter_workspace(identity, arguments)
        case FallbackRequest(state=state):
            return port.fallback_text(state)
        case InvokeRequest(handler=handler, arguments=arguments):
            return handler(arguments)
        case CallRequest(thunk=thunk):
            return thunk()
        case PrintRequest(text=text):
            print(text)
            return None
    raise TypeError(f"unknown verb request: {request!r}")
