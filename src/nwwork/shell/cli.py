"""The nwwork command line: one verb per action; a refusal says what failed, why, and how to fix it.

Exit status 0 means the verb did what it was asked; 1 means it refused or could not complete, and then
nothing it would have written was written. The read verbs (project, list) write nothing and take no
store lock. The write verbs write only the record file they decided, under the store lock. start
writes no record: it creates the lane folder and the worktree, and undoes its own folders on failure.
"""

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import NoReturn

from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused
from nwwork.application.build_projection import build_projection
from nwwork.application.observe_lanes import observe_lanes
from nwwork.application.plan_add_epic import plan_add_epic
from nwwork.application.plan_add_feature import plan_add_feature
from nwwork.application.plan_commitment import plan_ready, plan_unready
from nwwork.application.plan_start import plan_start
from nwwork.domain.epic import Epic
from nwwork.domain.epic_record import encode_epic
from nwwork.domain.feature_draft import FeatureDraft
from nwwork.domain.item_record import encode_item
from nwwork.domain.projection import Projection
from nwwork.domain.projection_document import encode_projection
from nwwork.domain.work_item import WorkItem
from nwwork.shell import git
from nwwork.shell.clock import now_seconds, utc_stamp
from nwwork.shell.recording import Recording
from nwwork.shell.session import Session, open_session
from nwwork.shell.start_facts_reader import read_start_facts
from nwwork.shell.start_lane import open_lane
from nwwork.shell.store_files import write_document
from nwwork.shell.store_lock import acquire, release
from nwwork.shell.store_reader import read_store
from nwwork.shell.worktree_facts import with_folder_facts


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        sys.stderr.write(
            f"WHAT: the command line is not valid: {message}\n"
            "WHY: nwwork accepts only the verbs and options it lists.\n"
            "HOW: run nwwork --help, or nwwork VERB --help, and use the form it shows.\n"
        )
        raise SystemExit(1)


def _refused(refusal: Refused) -> int:
    blocks = [
        f"WHAT: {defect.what}\nWHY: {defect.why}\nHOW: {defect.how}"
        for defect in refusal.defects
    ]
    sys.stderr.write("\n\n".join(blocks) + "\n")
    return 1


def _projection(session: Session) -> Built[Projection] | Refused:
    stored = read_store(session.store)
    if isinstance(stored, Refused):
        return stored
    items, epics = stored.value
    now = now_seconds()
    listing = git.worktrees(session.root)
    if isinstance(listing, Built):
        listing = Built(with_folder_facts(listing.value, now))
    observations = observe_lanes(items, listing)
    return Built(
        build_projection(
            items, epics, observations, utc_stamp(now), session.config.trunk
        )
    )


def _decided_write(
    session: Session,
    decide: Callable[
        [Session, tuple[WorkItem, ...], tuple[Epic, ...]], Built[Recording] | Refused
    ],
) -> int:
    stored = read_store(session.store)
    if isinstance(stored, Refused):
        return _refused(stored)
    items, epics = stored.value
    decided = decide(session, items, epics)
    if isinstance(decided, Refused):
        return _refused(decided)
    recording = decided.value
    if recording.path is not None and recording.document is not None:
        written = write_document(recording.path, recording.document)
        if isinstance(written, Refused):
            return _refused(written)
    print(recording.message)
    return 0


def _recorded(
    decide: Callable[
        [Session, tuple[WorkItem, ...], tuple[Epic, ...]], Built[Recording] | Refused
    ],
) -> int:
    session = open_session(Path.cwd(), Path.home())
    if isinstance(session, Refused):
        return _refused(session)
    locked = acquire(session.value.store)
    if isinstance(locked, Refused):
        return _refused(locked)
    try:
        code = _decided_write(session.value, decide)
    finally:
        released = release(locked.value)
    if isinstance(released, Refused):
        return _refused(released)
    return code


def _epic_add(args: argparse.Namespace) -> int:
    def decide(
        session: Session, items: tuple[WorkItem, ...], epics: tuple[Epic, ...]
    ) -> Built[Recording] | Refused:
        planned = plan_add_epic(epics, args.epic, args.description, args.goal)
        if isinstance(planned, Refused):
            return planned
        epic = planned.value
        return Built(
            Recording(
                path=session.store / "epics" / f"{epic.id.text}.json",
                document=encode_epic(epic),
                message=f"recorded epic {epic.id.text}",
            )
        )

    return _recorded(decide)


def _add(args: argparse.Namespace) -> int:
    def decide(
        session: Session, items: tuple[WorkItem, ...], epics: tuple[Epic, ...]
    ) -> Built[Recording] | Refused:
        draft = FeatureDraft(
            feature=args.feature,
            title=args.title,
            text=args.text,
            epic=args.epic,
            size=args.size,
            aliases=tuple(args.alias),
        )
        planned = plan_add_feature(items, epics, draft)
        if isinstance(planned, Refused):
            return planned
        item = planned.value
        return Built(
            Recording(
                path=session.store / "items" / f"{item.id.text}.json",
                document=encode_item(item),
                message=f"added {item.id.text} to the backlog",
            )
        )

    return _recorded(decide)


def _commitment(args: argparse.Namespace, ready: bool) -> int:
    def decide(
        session: Session, items: tuple[WorkItem, ...], epics: tuple[Epic, ...]
    ) -> Built[Recording] | Refused:
        planned = (
            plan_ready(items, args.feature, utc_stamp(now_seconds()))
            if ready
            else plan_unready(items, args.feature)
        )
        if isinstance(planned, Refused):
            return planned
        current = next(item for item in items if item.id == planned.value.id)
        verb = "ready" if ready else "backlog"
        if planned.value == current:
            return Built(
                Recording(
                    None, None, f"{args.feature} is already {verb}; nothing changed"
                )
            )
        return Built(
            Recording(
                path=session.store / "items" / f"{current.id.text}.json",
                document=encode_item(planned.value),
                message=f"{args.feature} is now {verb}",
            )
        )

    return _recorded(decide)


def _start(args: argparse.Namespace) -> int:
    session = open_session(Path.cwd(), Path.home())
    if isinstance(session, Refused):
        return _refused(session)
    stored = read_store(session.value.store)
    if isinstance(stored, Refused):
        return _refused(stored)
    items, _ = stored.value
    listing = git.worktrees(session.value.root)
    if isinstance(listing, Built):
        listing = Built(with_folder_facts(listing.value, now_seconds()))
    observations = observe_lanes(items, listing)
    facts = read_start_facts(
        session.value.root, session.value.config, items, args.feature
    )
    if isinstance(facts, Refused):
        return _refused(facts)
    planned = plan_start(
        items,
        session.value.config,
        args.feature,
        observations,
        facts.value,
        args.authorized_by,
    )
    if isinstance(planned, Refused):
        return _refused(planned)
    opened = open_lane(session.value.root, planned.value)
    if isinstance(opened, Refused):
        return _refused(opened)
    location = planned.value.location
    print(
        f"started {args.feature}: {location.path} on {location.branch} "
        f"at {planned.value.trunk_tip[:12]}"
    )
    if planned.value.authorized_by is not None:
        print("authorized by the human's words: " + planned.value.authorized_by)
    return 0


def _project(args: argparse.Namespace) -> int:
    if not args.json:
        return _refused(
            refuse(
                "ProjectNeedsJson: nwwork project",
                "The projection is the machine contract that the board reads, and this slice has no other form for it.",
                "Run nwwork project --json.",
            )
        )
    session = open_session(Path.cwd(), Path.home())
    if isinstance(session, Refused):
        return _refused(session)
    projection = _projection(session.value)
    if isinstance(projection, Refused):
        return _refused(projection)
    print(json.dumps(encode_projection(projection.value), indent=2, ensure_ascii=False))
    return 0


def _list(args: argparse.Namespace) -> int:
    session = open_session(Path.cwd(), Path.home())
    if isinstance(session, Refused):
        return _refused(session)
    projection = _projection(session.value)
    if isinstance(projection, Refused):
        return _refused(projection)
    for item in projection.value.items:
        state = "-" if item.state is None else item.state.value
        flags = ",".join(flag.value for flag in item.flags) or "-"
        print(f"{item.id}\t{state}\t{item.epic or '-'}\t{flags}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="nwwork",
        description="The work record: planning facts per feature, and the state derived from them and from git.",
    )
    verbs = parser.add_subparsers(
        dest="verb", required=True, metavar="VERB", parser_class=_Parser
    )

    epic = verbs.add_parser("epic", help="record an epic")
    epic_verbs = epic.add_subparsers(
        dest="epic_verb", required=True, metavar="VERB", parser_class=_Parser
    )
    epic_add = epic_verbs.add_parser(
        "add", help="record an epic with a description and a goal"
    )
    epic_add.add_argument(
        "epic", help="the epic id: lowercase letters, digits and hyphens"
    )
    epic_add.add_argument("--description", required=True, help="what the epic is")
    epic_add.add_argument("--goal", required=True, help="what the epic is for")
    epic_add.set_defaults(handler=_epic_add)

    add = verbs.add_parser("add", help="record a backlog feature")
    add.add_argument(
        "feature", help="the feature id: lowercase letters, digits and hyphens"
    )
    add.add_argument(
        "--title", required=True, help="what the feature is, in a few words"
    )
    add.add_argument("--text", default="", help="the request of the feature, in full")
    add.add_argument("--epic", default=None, help="the epic the feature belongs to")
    add.add_argument("--size", default=None, help="S, M or L")
    add.add_argument(
        "--alias",
        action="append",
        default=[],
        help="an old id of the feature; repeat for more",
    )
    add.set_defaults(handler=_add)

    ready = verbs.add_parser("ready", help="commit a feature to the current release")
    ready.add_argument("feature", help="the feature id")
    ready.set_defaults(handler=lambda args: _commitment(args, ready=True))

    unready = verbs.add_parser(
        "unready", help="withdraw a feature from the current release"
    )
    unready.add_argument("feature", help="the feature id")
    unready.set_defaults(handler=lambda args: _commitment(args, ready=False))

    start = verbs.add_parser("start", help="open the lane of a ready feature")
    start.add_argument("feature", help="the feature id")
    start.add_argument(
        "--authorized-by",
        metavar="TEXT",
        help="the human's words that authorize one more lane while lanes.open_limit lanes are already open; blank words are refused",
    )
    start.set_defaults(handler=_start)

    project = verbs.add_parser(
        "project", help="print the projection; it writes nothing"
    )
    project.add_argument(
        "--json", action="store_true", help="print the projection as JSON"
    )
    project.set_defaults(handler=_project)

    listing = verbs.add_parser(
        "list", help="print each feature with its state; it writes nothing"
    )
    listing.set_defaults(handler=_list)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    handler: Callable[[argparse.Namespace], int] = args.handler
    return handler(args)
