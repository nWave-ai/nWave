"""The document verb of the nwdes shell: the feature, product and overview pages, the delta and the acceptance lines they print."""

import os
import re
import shlex
from collections.abc import Mapping
from pathlib import Path

from nwcore.adapters.citation_reader import observe_citation, reference_text
from nwcore.adapters.git_query import in_worktree
from nwcore.adapters.program_search import program_resolves
from nwcore.adapters.rigor.limits_catalog import LimitsCatalog
from nwcore.configuration import resolve_value
from nwcore.domain.citation.judge import judge
from nwcore.domain.documents import readable
from nwcore.domain.documents.adr.adr_outputs import adr_outputs as register_outputs
from nwcore.domain.documents.adr.adr_release import AdrRelease
from nwcore.domain.documents.adr.declaration_snapshot import declaration_snapshot
from nwcore.domain.documents.adr.prepare_adr import prepare_adr
from nwcore.domain.documents.adr.release_outputs import release_outputs
from nwcore.domain.documents.overview import overview_outputs
from nwcore.domain.documents.product_sources import ProductSources
from nwcore.domain.location import protected_place
from nwcore.domain.paths.locator import split_locator
from nwcore.examine.resolve import resolved_examine_level
from nwcore.junit.mutants import read_mutants
from nwcore.record.empty import EMPTY
from nwcore.record.record import Record
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwdes import diagrams, documents, handoff
from nwdes.configuration import keys
from nwdes.destinations import (
    READABLE_BRIEF_DEFAULT,
    configuration_failed,
    document_directory,
    readable_directory,
    readable_paths,
    resolve,
)
from nwdes.projection import layout
from nwdes.shell import examine_acceptance
from nwdes.shell.filesystem import read_released_keys, real_place, remove_paths
from nwdes.shell.ports import DocumentPorts, IOFailure, Missing, Unreadable
from nwdes.shell.verb_support import (
    _brand,
    _commit_locations,
    _consent_tiers,
    _declared_entry,
    _emit,
    _inspection_failure,
    _named_failures,
    _read_named,
    _refusal,
)


def _remove_released(args, destinations, register, released):
    """Delete the files of the decisions this close released; they are gone from the register for good."""
    paths = tuple(
        destinations.adr_directory + "/" + entry.path
        for entry in register.value
        if entry.key.text in released
    )
    removed = remove_paths(args.repo_root, paths)
    if isinstance(removed, IOFailure):
        return _refusal(
            (
                Defect(
                    "OutputUnreadable: " + ", ".join(removed.unwritten),
                    f"Removing the released ADR files failed: {removed.reason}.",
                    "Correct the filesystem condition, then rerun the same nwdes design close; the release is already recorded.",
                ),
            )
        )
    for status, path in removed.paths:
        print(status, path)
    return 0


def _delta(args, initial=()):
    inputs = tuple(
        (flag, path, _read_named(path))
        for flag, path in (("--previous", args.previous), ("--new", args.new))
        if path is not None
    )
    parsed = tuple(
        (flag, path, handoff.parse(raw))
        for flag, path, raw in inputs
        if isinstance(raw, bytes)
    )
    defects = tuple(
        Defect(f"{defect.what} ({flag} {path})", defect.why, defect.how)
        for flag, path, result in parsed
        if isinstance(result, Refused)
        for defect in result.defects
    )
    failure = _named_failures(inputs, (*initial, *defects))
    if failure:
        return failure
    for change, path in handoff.compare(parsed[0][2].value, parsed[1][2].value):
        print(change, path)
    for identity in handoff.affected_slices(parsed[0][2].value, parsed[1][2].value):
        print("AFFECTED", identity)
    return 0


def _project(
    args,
    destinations,
    ports: DocumentPorts,
    initial=(),
    previous_path=None,
):
    brand = args.prepared_brand
    previous_raw = (
        ports.file(str(Path(args.repo_root) / previous_path))
        if previous_path is not None
        else None
    )
    previous = (
        Built(documents.ProductHandoff())
        if isinstance(previous_raw, Missing)
        else documents.parse_product(previous_raw)
        if isinstance(previous_raw, bytes)
        else None
    )
    handoffs = []
    defects = [*initial, *(previous.defects if isinstance(previous, Refused) else ())]
    unreadable = []
    if isinstance(previous_raw, Unreadable):
        unreadable.append(previous_raw)
    for path in args.handoff:
        file = Path(path)
        if not file.is_absolute():
            if isinstance(args.invocation.roots, Refused):
                continue
            file = Path(args.repo_root) / file
        raw = ports.file(str(file))
        if isinstance(raw, Missing):
            defects.append(
                Defect(
                    f"MissingFact: --handoff {path}",
                    "The named feature handoff does not exist.",
                    "Supply an existing feature handoff.",
                )
            )
        elif isinstance(raw, Unreadable):
            unreadable.append(raw)
        else:
            parsed = handoff.parse(raw)
            if isinstance(parsed, Refused):
                defects.extend(parsed.defects)
            else:
                handoffs.append(parsed.value)
    failure = _inspection_failure(defects, unreadable, brand)
    if failure:
        return 1 if args.configuration_operational else failure
    outputs = documents.project_outputs(
        previous.value, tuple(handoffs), destinations, brand.value
    )
    gate = readable.readable_gate(
        outputs, args.readable_language, describe=diagrams.describe
    )
    if isinstance(gate, Refused):
        return _refusal(gate.defects)
    return _emit(ports, outputs)


def _product_sources(ports: DocumentPorts, repo_root, directory):
    """The two product texts as the overview reads them, and the files it cannot decode."""
    unreadable = []
    texts = {}
    for name in documents.PRODUCT_FILES:
        path = str(Path(repo_root) / directory / name)
        raw = ports.file(path)
        texts[name] = None
        if isinstance(raw, Unreadable):
            unreadable.append(raw)
        elif isinstance(raw, bytes):
            try:
                texts[name] = raw.decode("utf-8")
            except UnicodeDecodeError as error:
                unreadable.append(Unreadable(path, str(error)))
    sources = ProductSources(*(texts[name] for name in documents.PRODUCT_FILES))
    return sources, unreadable


def _readable_language(tiers):
    """The language of the readable brief when the setting is on, else None."""
    readable_brief = resolve_value(
        tiers, keys.DOCUMENTS_READABLE_BRIEF, READABLE_BRIEF_DEFAULT
    )
    return (
        readable_brief["language"]
        if isinstance(readable_brief, dict) and readable_brief.get("enabled") is True
        else None
    )


def _overview(args, ports: DocumentPorts, initial, directory, adr_directory):
    brand = args.prepared_brand
    defects = list(initial)
    if directory is None or adr_directory is None:
        return _refusal(defects)
    if args.feature is not None:
        defects.append(
            Defect(
                "PartInvalid: --feature",
                "The overview covers the whole project, so a feature selection would be silently ignored.",
                "Drop --feature to write the overview, or run nwdes document --feature <name> for that feature's page.",
            )
        )
    if args.handoff:
        defects.append(
            Defect(
                "PartInvalid: --handoff",
                "The overview reads the product files, not feature handoffs, so a handoff would be silently ignored.",
                "Drop --handoff to write the overview, or run nwdes document --product --handoff <file> for the project brief.",
            )
        )
    sources, unreadable = _product_sources(ports, args.repo_root, directory)
    register = ports.register(adr_directory)
    if isinstance(register, Unreadable):
        unreadable.append(register)
    elif isinstance(register, Refused):
        defects.extend(register.defects)
    failure = _inspection_failure(defects, unreadable, brand)
    if failure:
        return 1 if args.configuration_operational else failure
    outputs = overview_outputs(
        sources,
        register.value if isinstance(register, Built) else (),
        directory,
        adr_directory,
        brand.value,
        documents.OVERVIEW_WORDING,
    )
    if isinstance(outputs, Refused):
        return _refusal(outputs.defects)
    gate = readable.readable_gate(
        outputs.value, args.readable_language, describe=diagrams.describe
    )
    if isinstance(gate, Refused):
        return _refusal(gate.defects)
    return _emit(ports, outputs.value)


def _command_program(command):
    words = shlex.shlex(command, posix=True)
    words.whitespace_split = True
    words.commenters = ""
    try:
        return next(words, None)
    except ValueError:
        return None


def resolve_programs(root, commands, *, path=None) -> handoff.ProgramResolution:
    programs = {
        command: _command_program(command)
        for command in dict.fromkeys(command for _, command in commands)
    }
    resolved = {
        program: program_resolves(root, program, path)
        for program in dict.fromkeys(programs.values())
    }
    return Record((command, resolved[program]) for command, program in programs.items())


def _reference_resolves(root, locator, symbol):
    """The shell's answer for one reuse row: its file lies under the root, its line exists, and its symbol occurs."""
    path, line = split_locator(locator)
    if not symbol.strip():
        return False
    text = reference_text(root, path)
    if text is None:
        return False
    return (
        line.isdigit()
        and 1 <= int(line) <= len(text.splitlines())
        and re.search(r"\b" + re.escape(symbol) + r"\b", text) is not None
    )


def _resolve_references(root, sites):
    return {site: _reference_resolves(root, *site) for site in sites}


def _resolve_coverage(root, citations):
    return {
        citation: judge(citation, observe_citation(root, citation.test_path))
        for citation in citations
    }


def _work_size(previous):
    """The size the feature's work record holds, or None when no handoff reads."""
    if previous is None or not isinstance(previous.result, Built):
        return None
    return previous.result.value.work.get("size")


def _inspected_output(args, raw, previous):
    if raw is None:
        return raw
    if args.verb == "design":
        return handoff.inspect_output(
            args.verb,
            raw,
            policy=args.policy,
            resolution=_resolve_references(
                args.repo_root, handoff.reference_sites(raw)
            ),
            size=_work_size(previous),
            rules=layout.flow().rules,
        )
    if args.verb in handoff.ASKED_KINDS:
        return handoff.inspect_output(
            args.verb, raw, policy=args.policy, rules=layout.flow().rules
        )
    return raw


def _prepare_transition(args, previous, raw):
    output = _inspected_output(args, raw, previous)
    commands = handoff.invocation_commands(args.invocation, previous, output)
    programs = resolve_programs(args.repo_root, commands)
    coverage = _resolve_coverage(
        args.repo_root,
        handoff.coverage_citations(args.verb, output, previous),
    )
    return handoff.prepare_invocation(
        args.invocation,
        previous,
        output,
        programs=programs,
        resolution=coverage,
        rules=layout.flow().rules,
    )


_SCOPE_DIRECTORY_KEYS = {
    "feature": keys.FEATURE_DIRECTORY,
    "epic": keys.EPIC_DIRECTORY,
    "project": keys.PROJECT_DIRECTORY,
}


def _declaring_key(tiers, candidates):
    """The first candidate key some tier declares: the key that sets a place. The documents root sets it when none does."""
    for key in candidates:
        if key is not None and any(key in tier.values for tier in tiers):
            return key
    return keys.DOCUMENTS_ROOT


def _protected_folders(tiers, repo_root):
    """The protected folders as (configured text, real segments): the configured list, or the default one."""
    configured = resolve_value(
        tiers, keys.DOCUMENTS_PROTECTED, keys.DOCUMENTS_PROTECTED_DEFAULT
    )
    if not isinstance(configured, (list, tuple)):
        return ()
    real = (
        (folder, real_place(repo_root, folder))
        for folder in configured
        if isinstance(folder, str)
    )
    return tuple((text, parts) for text, parts in real if parts is not None)


# The folder keys nwdes reads: each is a place of its own, checked whatever the other keys say.
_FOLDER_KEYS = (
    keys.DOCUMENTS_ROOT,
    keys.NWDES_DIRECTORY,
    keys.FEATURE_DIRECTORY,
    keys.EPIC_DIRECTORY,
    keys.PROJECT_DIRECTORY,
    keys.ADR_DIRECTORY,
)


def _folder_value(tiers, key):
    """The folder a declared key names: its value, or the raw value a tier refused (a '..' segment, say) so the real
    place still shows. None when no tier declares a folder for the key."""
    value = resolve_value(tiers, key, None)
    if isinstance(value, str):
        return value
    return next(
        (raw for tier in tiers if isinstance(raw := tier.refused.get(key), str)),
        None,
    )


def _place_defects(tiers, args, directory, adr_directory):
    """Refuse each documents place whose real folder lies inside a protected folder, one defect per key.

    The declared folder keys come first, each checked by itself; the resolved folders of the kinds follow and add only a
    key not yet refused. So a protected root is refused even when the feature and ADR folders are pinned elsewhere.
    """
    folders = _protected_folders(tiers, args.repo_root)
    scope_key = _SCOPE_DIRECTORY_KEYS.get(args.scope.kind.lower())
    places = (
        *((key, _folder_value(tiers, key)) for key in _FOLDER_KEYS),
        (_declaring_key(tiers, (keys.NWDES_DIRECTORY, scope_key)), directory),
        (_declaring_key(tiers, (keys.ADR_DIRECTORY,)), adr_directory),
    )
    found = {}
    for key, folder in places:
        if key in found or folder is None:
            continue
        real = real_place(args.repo_root, folder)
        inside = (
            protected_place.protected_by(real, folders) if real is not None else None
        )
        if inside is not None:
            found[key] = protected_place.placement_defect(
                key, "/".join(real), inside, keys.DOCUMENTS_PROTECTED
            )
    return tuple(found.values())


def _mutants_defects(args, ports: DocumentPorts):
    """Refuse a slice set whose --mutants names no file or no readable JSON list of mutants (t-1132).
    The oracle approval reads the same file again and keeps its own refusal."""
    declared = getattr(args, "mutants", None) if args.verb == "slice" else None
    if not declared:
        return ()
    confined = ports.confinement((declared,))
    if isinstance(confined, Refused):
        return tuple(confined.defects)
    raw = ports.file(str(Path(args.repo_root) / declared))
    if isinstance(raw, Missing):
        return (
            Defect(
                f"MissingFact: --mutants {declared}",
                f"{declared} does not exist, so no mutant can be read and no identity can be targeted.",
                f"Create {declared} as a JSON list of {{path, old, new, targets}} mutants, then rerun "
                "the same nwdes slice set command.",
            ),
        )
    if isinstance(raw, Unreadable):
        return (
            Defect(
                f"InputUnreadable: {declared}",
                f"{declared} could not be read: {raw.reason}.",
                "Make the file readable as UTF-8, then rerun the same nwdes slice set command.",
            ),
        )
    if read_mutants(raw) is None:
        return (
            Defect(
                f"MutantsMalformed: --mutants {declared}",
                f"{declared} is not a JSON list of mutant objects with exactly the keys path, old, new "
                "and targets, so no mutant can be read.",
                f"Write {declared} as a JSON list whose objects have exactly the keys path, old, new and "
                "targets (targets a non-empty list of identities), then rerun the same nwdes slice set "
                "command.",
            ),
        )
    return ()


def _document(args, ports: DocumentPorts, initial=(), raw=None, existing=None):
    defects = [*initial]
    defects.extend(_mutants_defects(args, ports))
    brand = _brand(ports)
    args.prepared_brand = brand
    configuration_ready = (
        isinstance(args.invocation.roots, Built) and args.scope is not None
    )
    tier_kinds = (
        "global",
        "repository",
        *(
            (args.scope.kind.lower(),)
            if not args.product and args.scope is not None
            else ()
        ),
    )
    tiers = (
        tuple(ports.configuration(kind, args.scope) for kind in tier_kinds)
        if configuration_ready
        else ()
    )
    resolved = resolve(tiers, args.scope) if configuration_ready else None
    defects.extend(
        resolved.defects
        if isinstance(resolved, Refused)
        else (defect for tier in tiers for defect in tier.defects)
    )
    destinations = resolved.value if isinstance(resolved, Built) else None
    adr_directory = document_directory(tiers, "adr") if configuration_ready else None
    known_paths = readable_paths(tiers, args.scope) if configuration_ready else ()
    directory = readable_directory(tiers, args.scope) if configuration_ready else None
    confined = (
        ports.confinement(
            (*known_paths, *((adr_directory,) if adr_directory is not None else ()))
        )
        if configuration_ready
        else None
    )
    if isinstance(confined, Refused):
        defects.extend(confined.defects)
    if configuration_ready:
        defects.extend(_place_defects(tiers, args, directory, adr_directory))
    args.configuration_operational = configuration_failed(tiers)
    args.readable_language = _readable_language(tiers)
    if args.product and getattr(args, "overview", False):
        return _overview(args, ports, defects, directory, adr_directory)
    if args.product:
        return _project(
            args,
            destinations,
            ports,
            defects,
            directory + "/handoff.json" if directory is not None else None,
        )
    register = ports.register(adr_directory) if adr_directory is not None else None
    unreadable = [register] if isinstance(register, Unreadable) else []
    if isinstance(register, Refused):
        defects.extend(register.defects)
    if existing is None:
        existing = (
            ports.file(str(Path(args.repo_root) / directory / "handoff.json"))
            if directory is not None
            else None
        )
    previous = None
    inspected = None
    if isinstance(existing, Unreadable):
        unreadable.append(existing)
    if isinstance(existing, bytes):
        inspected = handoff.inspect_handoff(existing)
        if isinstance(inspected.result, Built):
            previous = inspected.result.value
    result = None
    if isinstance(existing, (bytes, Missing)):
        result = _prepare_transition(args, inspected, raw)
        if isinstance(result, Refused):
            defects.extend(result.defects)
    elif raw is not None:
        shape = handoff.check_output(
            args.verb,
            raw,
            None,
            args.invocation.values["slice"],
            rules=layout.flow().rules,
        )
        if isinstance(shape, Refused):
            defects.extend(shape.defects)
    adr_result = None
    decoded = (
        result.output
        if isinstance(result, handoff.InvocationRefused)
        else result.value.output
        if isinstance(result, Built)
        else handoff.inspect_output(args.verb, raw, rules=layout.flow().rules)
        if raw is not None
        else None
    )
    released = ()
    if (
        args.verb == "design"
        and isinstance(register, Built)
        and decoded is not None
        and decoded.outcome == "accepted"
        and isinstance(decoded.payload, Mapping)
    ):
        released = tuple(
            row["key"] for row in decoded.payload.get("retired_adrs", ()) or ()
        )
        adr_result = prepare_adr(
            documents.ADR_SPECS,
            register.value,
            decoded.payload.get("adrs", ()),
            (previous.design or {}).get("adrs", ()) if previous is not None else (),
            AdrRelease(
                released,
                tuple(
                    row["key"]
                    for row in (getattr(previous, "design", None) or {}).get(
                        "retired_adrs", ()
                    )
                ),
                read_released_keys(args.repo_root, adr_directory),
            ),
        )
        if isinstance(adr_result, Refused):
            defects.extend(adr_result.defects)
    refreshed = None
    if inspected is not None and args.verb != "design" and isinstance(register, Built):
        refreshed = declaration_snapshot(
            documents.ADR_SPECS, inspected.part("design"), register.value
        )
        if isinstance(refreshed, Refused):
            defects.extend(refreshed.defects)
    failure = _inspection_failure(defects, unreadable, brand)
    if failure:
        return 1 if args.configuration_operational else failure
    completed = handoff.finish(result)
    if isinstance(completed, Refused):
        return _refusal(completed.defects)
    current = completed.value
    if adr_result is not None:
        adr_result = adr_result.value.build()
        if isinstance(adr_result, Refused):
            return _refusal(adr_result.defects)
    if args.verb == "feature" and current is previous:
        adr_outputs = register_outputs(
            register.value,
            destinations.adr_directory,
            (current.design or {}).get("adrs", ()),
        )
        paths = (
            *(output.path for output in adr_outputs),
            *(path for _, path in destinations.briefs),
            *(
                (path[:-3] + ".html" for _, path in destinations.briefs)
                if destinations.html_pages
                else ()
            ),
            destinations.handoff,
        )
        for path in paths:
            print("UNCHANGED", path)
        return 0
    adr_outputs = ()
    if adr_result is not None:
        current = handoff.snapshot_adrs(current, adr_result.value.snapshot)
        predecessors = tuple(
            row["supersedes"]
            for row in decoded.payload.get("adrs", ())
            if "supersedes" in row
        )
        adr_outputs = register_outputs(
            adr_result.value.register,
            destinations.adr_directory,
            adr_result.value.snapshot,
            predecessors,
        ) + release_outputs(
            destinations.adr_directory, decoded.payload.get("retired_adrs", ()) or ()
        )
    elif current.design:
        if isinstance(refreshed, Built):
            current = handoff.snapshot_adrs(current, refreshed.value)
        adr_outputs = register_outputs(
            register.value,
            destinations.adr_directory,
            current.design.get("adrs", ()),
        )
    outputs = documents.feature_outputs(
        current,
        destinations,
        brand.value,
        adr_outputs,
        readable_language=args.readable_language,
    )
    if isinstance(outputs, Refused):
        return _refusal(outputs.defects)
    result = _emit(ports, outputs.value)
    if result == 0 and released:
        result = _remove_released(args, destinations, register, released)
    if result == 0:
        for notice in current.withdrawals:
            print(notice)
    if result == 0 and args.verb == "examine":
        for notice in handoff.waiver_notices(
            current.examination,
            (current.expectations or EMPTY).get("waivers", EMPTY),
        ):
            print(notice)
        for line in handoff.residual_lines(
            current.examination or {}, current.expectations, current.facts
        ):
            print(line)
        print(
            handoff.examination_outcome(
                current.examination, (), current.expectations, current.outside
            )
        )
        last = _last_allowed_examination(args, destinations, current)
        for line in handoff.observation_gap_guidance(
            handoff.binding_verdicts(current.examination or {}, current.expectations),
            _scope_flag(args),
            last=last,
        ):
            print(line)
        for line in handoff.not_examined_guidance(
            current.examination or {},
            current.expectations,
            current.facts,
            _scope_flag(args),
            last=last,
        ):
            print(line)
    if result == 0 and args.verb == "expectations":
        _print_acceptance(args, destinations, current)
    return result


def _scope_flag(args):
    """The feature or epic flag the command ran with, as the owner types it again."""
    return (
        shlex.join(("--feature", args.feature))
        if args.feature
        else shlex.join(("--epic", args.epic))
    )


def _acceptance_context(args, destinations):
    """What an owner's acceptance by waiver reads: the rounds directory, the handoff path, the limit and the level.

    Built(None) outside a git worktree, where no examination rounds are kept; Refused when a setting cannot be read.
    """
    loaded = LimitsCatalog.read()
    if isinstance(loaded, Refused):
        return loaded
    if not in_worktree(args.repo_root, os.environ):
        return Built(None)
    locations = _commit_locations(args.repo_root)
    if isinstance(locations, Refused):
        return locations
    tiers, defects = _consent_tiers(args, None)
    if defects:
        return checked(None, defects)
    level, _ = resolved_examine_level(
        loaded.value.examine,
        _declared_entry(tiers, "repository", keys.EXAMINE_LEVEL),
        _declared_entry(tiers, "global", keys.EXAMINE_LEVEL),
    )
    return Built(
        (
            locations.value.workspaces,
            str(Path(args.repo_root) / destinations.handoff),
            loaded.value.examine,
            level,
        )
    )


def _last_allowed_examination(args, destinations, current):
    """Whether the examination being closed now is the last its level allows and ended indeterminate."""
    context = _acceptance_context(args, destinations)
    if isinstance(context, Refused) or context.value is None:
        return False
    outcome, counts = handoff.examination_decision(
        current.examination, (), current.expectations, current.outside
    )
    admitted = examine_acceptance.admission(
        *context.value, counting=outcome if counts else None
    )
    return not isinstance(admitted, Refused) and admitted.value is None


def _print_acceptance(args, destinations, current):
    """At the last allowed examination, print the outcome the owner's waivers derive; nothing elsewhere."""
    examination = current.examination
    if not examination:
        return
    context = _acceptance_context(args, destinations)
    if isinstance(context, Refused):
        _refusal(context.defects)
        return
    if context.value is None:
        return
    admitted = examine_acceptance.admission(*context.value)
    if isinstance(admitted, Refused):
        _refusal(admitted.defects)
        return
    if admitted.value is not None:
        return
    covered = handoff.accepted_gap_rows(
        examination, (current.expectations or EMPTY).get("waivers", EMPTY)
    )
    derived = handoff.examination_outcome(
        examination, covered, current.expectations, current.outside
    )
    if derived == "accepted":
        print(
            "ACCEPTED BY WAIVER "
            + ", ".join(covered)
            + ": the owner waived the observation gaps of the last allowed examination; no examination is counted."
        )
    print(derived)
