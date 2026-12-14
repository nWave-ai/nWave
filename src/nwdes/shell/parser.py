"""The argparse grammar of the nwdes command line, built from the grammar tables and the draft kinds."""

import argparse
from functools import cache

from nwcore.domain.documents.commit_types import CommitType
from nwdes import commits, drafts, grammar, prompts
from nwdes.configuration import keys
from nwdes.shell import grammar_catalog
from nwdes.shell.nwdes_parser import NwdesParser
from nwdes.shell.role_text import RoleText


_INSPECTION_TRAILING = {"PATH": "*", "NAME": 1, "-- ARGV": argparse.REMAINDER}


def _role_parser(entry, kind, *, replay=False):
    commands = entry.add_subparsers(dest="role_record", required=True)
    if kind == "examine":
        for command in grammar.EXAMINATION_COMMANDS:
            leaf = commands.add_parser(command.action, add_help=False)
            leaf.set_defaults(examination_action=command.action)
            for argument in command.arguments:
                if argument.flag.startswith("--") and argument.flag != "-- ARGV":
                    leaf.add_argument(argument.flag, required=True)
                else:
                    leaf.add_argument(
                        "arguments", nargs=_INSPECTION_TRAILING[argument.flag]
                    )
    records = {}
    for verb in drafts.role_verbs(kind):
        if verb.record:
            if verb.record not in records:
                parent = commands.add_parser(verb.record, add_help=False)
                records[verb.record] = parent.add_subparsers(
                    dest="role_action", required=True
                )
            leaf = records[verb.record].add_parser(verb.action, add_help=False)
        else:
            leaf = commands.add_parser(verb.action, add_help=False)
        leaf.set_defaults(role_verb=verb.name)
        if kind == "review":
            leaf.set_defaults(review_replay=replay)
        grouped = {}
        for names in verb.exclusive:
            group = leaf.add_mutually_exclusive_group(
                required=names in (("shared", "in"), ("at", "id"), ("id", "at"))
            )
            grouped.update((name, group) for name in names)
        for field in verb.fields:
            owner = grouped.get(field.name, leaf)
            options = {"dest": field.name.replace("-", "_"), "default": None}
            if field.spec.kind == "boolean":
                owner.add_argument(
                    "--" + field.name,
                    action="store_true",
                    required=field.required,
                    **options,
                )
                continue
            if field.text:
                group = (
                    owner
                    if field.repeated
                    else owner.add_mutually_exclusive_group(required=field.required)
                )
                for suffix in ("", "-file"):
                    group.add_argument(
                        "--" + field.name + suffix,
                        action=RoleText,
                        const=field.repeated,
                        **options,
                    )
                continue
            if field.repeated:
                options["action"] = "append"
            if field.spec.kind == "integer":
                options["type"] = int
            if field.choices:
                options["choices"] = field.choices
            if field.name not in grouped:
                # Product coverage owns the actionable WHAT/WHY/HOW refusal.
                options["required"] = field.required and not (
                    field.role_refused
                    or (replay and kind == "review" and field.name == "subject")
                )
            owner.add_argument("--" + field.name, **options)


def _parser(*, replay=False):
    common = NwdesParser(add_help=False)
    for option in grammar.SINGLE_OPTIONS:
        common.add_argument("--" + option)
    for option in grammar.REPEATED_OPTIONS:
        if option == "handoff":
            common.add_argument("--handoff", action="extend", nargs="+", default=[])
        else:
            common.add_argument(
                "--" + option,
                action="append",
                default=None if option in ("decision", "constraint") else [],
            )
    common.add_argument("--product", action="store_true")
    parser = NwdesParser(
        prog="nwdes",
        description="Build canonical handoffs and render their briefs from supplied values.",
        add_help=False,
    )
    verbs = parser.add_subparsers(dest="verb")
    for verb in grammar.VERBS:
        if verb.name == "commit":
            entry = verbs.add_parser("commit", add_help=False)
            for option in (
                "repo-root",
                "project-root",
                "global-config",
                "feature",
                "epic",
                "slice",
            ):
                entry.add_argument("--" + option)
            entry.add_argument(
                "--role",
                required=True,
                choices=tuple(role.value for role in commits.Role),
            )
            entry.add_argument(
                "--type",
                choices=tuple(kind.value for kind in CommitType),
            )
            entry.add_argument("--description", required=True)
            entry.add_argument("--scope", dest="message_scope")
            entry.add_argument("--body")
            entry.add_argument("--path", action="append", default=[])
            continue
        if verb.name == "measure":
            entry = verbs.add_parser("measure", add_help=False)
            for option in grammar.MEASURE_OPTIONS:
                entry.add_argument("--" + option, action="append")
            continue
        if verb.name in drafts.KINDS:
            _role_parser(
                verbs.add_parser(verb.name, add_help=False), verb.name, replay=replay
            )
            continue
        if verb.name == "lane":
            entry = verbs.add_parser("lane", add_help=False)
            entry.add_argument("action", choices=verb.actions)
            for option in (
                "repo-root",
                "feature",
                "key",
                "expected",
                "candidate",
                "min-free-gib",
                "authorized-by",
            ):
                entry.add_argument("--" + option)
            continue
        if verb.name == "adr":
            entry = verbs.add_parser("adr", add_help=False)
            entry.add_argument("action", choices=verb.actions)
            for option in ("repo-root", "project-root", "global-config", "key", "by"):
                entry.add_argument("--" + option)
            continue
        if verb.name in ("prompt", "packet"):
            entry = verbs.add_parser(verb.name, add_help=False)
            options = (
                grammar.PROMPT_OPTIONS
                if verb.name == "prompt"
                else grammar.PACKET_OPTIONS
            )
            for option in options:
                entry.add_argument(
                    "--" + option,
                    help=grammar.ROOT_CONTEXT_HELP
                    if option == "root-context"
                    else None,
                    choices=tuple(value.value for value in prompts.JevAuthorization)
                    if option == keys.JEV
                    else None,
                )
            if verb.name == "prompt":
                entry.add_argument(
                    "--baseline-failure", action="append", nargs=2, default=[]
                )
                entry.add_argument("--project-root")
                entry.add_argument("--global-config")
            continue
        entry = verbs.add_parser(verb.name, parents=[common], add_help=False)
        if verb.name == "document":
            entry.add_argument("--overview", action="store_true")
            for option in ("kind", "name", "body-file"):
                entry.add_argument("--" + option)
            # The action is optional: the document command renders its briefs without one, as before.
            entry.add_argument(
                "action", choices=tuple(a for a in verb.actions if a), nargs="?"
            )
        elif verb.actions:
            entry.add_argument("action", choices=verb.actions)
    return parser


@cache
def parsers():
    grammar_catalog.ensure_bound()
    return _parser(), _parser(replay=True)
