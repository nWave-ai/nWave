"""The lane verb of the nwdes shell: open, compose, rekey and integrate a delivery lane."""

import argparse
import re
from collections.abc import Mapping
from pathlib import Path

from nwcore.domain.documents.adr.filename import parse_adr_filename
from nwcore.domain.documents.adr.read_register import read_adr
from nwcore.domain.documents.adr.rekey import RekeyRegisters
from nwcore.domain.documents.adr.rekey_adr import rekey_adr
from nwcore.domain.schema.unavailable_input import UnavailableInput
from nwcore.paths import machine_config
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwdes import documents, handoff, lanes
from nwdes.destinations import (
    configuration_failed,
    document_directory,
    readable_directory,
    readable_paths,
    resolve,
)
from nwdes.shell.configuration_tiers import read_lane_configuration
from nwdes.shell.filesystem import ensure_exclude, read_register_files, remove_paths
from nwdes.shell.git import observe_lane
from nwdes.shell.ports import ConfigurationRead, IOFailure, Unreadable
from nwdes.shell.verb_support import (
    _brand,
    _document_ports,
    _emit,
    _inspection_failure,
    _refusal,
)


def _lane(args):
    from nwcore.adapters.configuration.cache_folder_of import cache_folder_of
    from nwcore.adapters.lane import lane_removal
    from nwcore.domain.lane.compose_plan import ComposePlan
    from nwcore.domain.lane.integrated import integrated as check_integrated
    from nwcore.domain.lane.integration_plan import IntegrationPlan
    from nwcore.domain.lane.lanes_root import configured_lanes_root
    from nwcore.domain.lane.rekey_plan import RekeyPlan
    from nwcore.domain.storage.cache_folder import default_cache_folder
    from nwcore.git.git_run import GitNotRun
    from nwcore.git.invoke import invoke
    from nwcore.lane.open.system_ports import remove_lane_folder
    from nwdes.lanes import integrate_remedy

    configuration = (
        read_lane_configuration(
            args.repo_root,
            str(machine_config.machine_config_path(Path.home())),
            reads=args.configuration_reads,
        )
        if args.repo_root
        else ConfigurationRead({}, (), False)
    )
    config, defects = configuration.values, configuration.defects
    home = Path.home()
    resolved = (
        cache_folder_of(Path(args.repo_root), home)
        if args.repo_root
        else Built(default_cache_folder(home))
    )
    if isinstance(resolved, Refused):
        defects = (*defects, *resolved.defects)
        cache = default_cache_folder(home)
    else:
        cache = resolved.value
    args.configuration_defects = bool(defects)
    args.lanes_root = configured_lanes_root(dict(config))
    observed, failures = observe_lane(
        args.repo_root, args.feature, args.action, config, vars(args)
    )
    observed["configuration_errors"] = defects
    resources = _lane_rekey_inputs(args, observed) if args.action == "rekey" else None
    prepared = lanes.prepare_lane(
        args.action,
        vars(args),
        observed,
        resources["inspection"] if resources else None,
    )
    if resources:
        defects = (*defects, *resources["defects"])
        failures = (*failures, *resources["failures"])
    defects = (*defects, *(prepared.defects if isinstance(prepared, Refused) else ()))
    failure = _inspection_failure(
        defects, failures, resources["brand"] if resources else None
    )
    if failure:
        return (
            1
            if configuration.operational or (resources and resources["operational"])
            else failure
        )
    plan = prepared.value
    if isinstance(plan, IntegrationPlan):
        if not plan.already_integrated:
            command = ("merge", "--ff-only", plan.candidate.tip)
            result = invoke(plan.checkout.root, command, environment=None)
            if _git_failure(result, command, args):
                return 1
        command = ("rev-parse", "refs/heads/" + plan.checkout.branch)
        actual = invoke(plan.checkout.root, command, environment=None)
        if _git_failure(actual, command, args):
            return 1
        integrated = check_integrated(
            plan.candidate,
            actual.stdout.decode().strip(),
            integrate_remedy(args.repo_root, args.feature),
        )
        if isinstance(integrated, Refused):
            _refusal(integrated.defects)
            return 1
        print("INTEGRATED", integrated.value.commit)
        removed = remove_paths(
            str(Path(plan.location.root) / plan.location.path),
            tuple(item.path for item in plan.disposable),
        )
        if isinstance(removed, IOFailure):
            _effect_failure(
                args,
                "RemovePaths " + ", ".join(item.path for item in plan.disposable),
                f"The filesystem refused the change: {removed.reason}.",
            )
            return 1
        for status, path in removed.paths:
            print(status, path)
        folder = _lane_temporary_folder(
            plan.location.root, plan.location.feature, cache
        )
        if folder is not None:
            try:
                remove_lane_folder(folder)
            except OSError as error:
                _effect_failure(
                    args,
                    "RemoveLaneFolder " + str(folder.path),
                    f"The filesystem refused the change: {error.strerror or error}.",
                )
                return 1
            print("REMOVED", folder.path)
        try:
            lane_removal.remove_lane_environment(
                Path(plan.location.root), plan.location.feature
            )
        except OSError as error:
            _effect_failure(
                args,
                "RemoveLaneEnvironment " + plan.location.feature,
                f"The filesystem refused the change: {error.strerror or error}.",
            )
            return 1
        if plan.worktree:
            result = invoke(
                plan.location.root,
                ("worktree", "remove", plan.location.path),
                environment=None,
            )
            if _git_failure(result, ("worktree", "remove", plan.location.path), args):
                return 1
            print("REMOVED", plan.location.path)
        if plan.branch:
            # Compare and delete only the lane tip admitted as contained in CANDIDATE.
            command = (
                "update-ref",
                "-d",
                "refs/heads/" + plan.location.branch,
                plan.branch,
            )
            result = invoke(plan.location.root, command, environment=None)
            if _git_failure(result, command, args):
                return 1
        if plan.branch or not plan.worktree:
            section = "branch." + plan.location.branch
            command = (
                "config",
                "--local",
                "--get-regexp",
                "^" + re.escape(section) + r"\.",
            )
            result = invoke(plan.location.root, command, environment=None)
            if isinstance(result, GitNotRun) or result.code != 1:
                if _git_failure(result, command, args):
                    return 1
                command = ("config", "--local", "--remove-section", section)
                result = invoke(plan.location.root, command, environment=None)
                if _git_failure(result, command, args):
                    return 1
            if plan.branch:
                print("REMOVED", plan.location.branch)
        return 0
    if isinstance(plan, RekeyPlan):
        outputs = rekey_adr(
            resources["inspection"].result.value,
            RekeyRegisters(resources["register"], observed.get("trunk_register", ())),
            plan.key,
            resources["destinations"],
            resources["brand"].value,
            snapshot_adrs=handoff.snapshot_adrs,
            feature_outputs=documents.feature_outputs,
        )
        if isinstance(outputs, Refused):
            return _refusal(outputs.defects)
        written = _emit(resources["ports"], outputs.value)
        if written:
            return written
        original = next(
            entry.path for entry in resources["register"] if entry.key.text == plan.key
        )
        removed = remove_paths(
            str(Path(plan.location.root) / plan.location.path),
            (resources["destinations"].adr_directory + "/" + original,),
        )
        if isinstance(removed, IOFailure):
            _effect_failure(
                args,
                "RemovePaths "
                + resources["destinations"].adr_directory
                + "/"
                + original,
                f"The filesystem refused the change: {removed.reason}.",
            )
            return 1
        for status, path in removed.paths:
            print(status, path)
        return 0
    if isinstance(plan, ComposePlan):
        result = invoke(
            str(Path(plan.location.root) / plan.location.path),
            ("merge", "--no-edit", "refs/heads/" + plan.trunk),
            environment=None,
        )
        if _git_failure(
            result, ("merge", "--no-edit", "refs/heads/" + plan.trunk), args
        ):
            return 1
        tip = invoke(
            plan.location.root,
            ("rev-parse", "refs/heads/" + plan.location.branch),
            environment=None,
        )
        if _git_failure(tip, ("rev-parse", "refs/heads/" + plan.location.branch), args):
            return 1
        print("EXPECTED", plan.expected)
        print("CANDIDATE", tip.stdout.decode().strip())
        return 0
    if plan.present:
        print("PRESENT")
        return 0
    exclusion = ensure_exclude(plan.location.root, plan.location.path)
    if isinstance(exclusion, IOFailure):
        _effect_failure(
            args,
            "EnsureExclude .git/info/exclude",
            f"The filesystem refused the change: {exclusion.reason}.",
        )
        return 1
    result = invoke(
        plan.location.root,
        (
            "worktree",
            "add",
            "-b",
            plan.location.branch,
            plan.location.path,
            "refs/heads/" + plan.trunk,
        ),
        environment=None,
    )
    if _git_failure(
        result,
        (
            "worktree",
            "add",
            "-b",
            plan.location.branch,
            plan.location.path,
            "refs/heads/" + plan.trunk,
        ),
        args,
    ):
        return 1
    print("OPENED")
    if plan.authorized_by is not None:
        print("authorized by the human's words: " + plan.authorized_by)
    _print_live_lanes(args.repo_root)
    return 0


def _print_live_lanes(repo_root):
    """Prints the live lanes of the repository after a lane is opened: the count and the name of each linked worktree."""
    from nwcore.adapters.lane import worktree_git
    from nwcore.domain.lane.git_hooks_error import GitHooksError
    from nwcore.domain.lane.live_lanes import live_lane_names, live_lanes_text

    try:
        listing = worktree_git.worktree_listing(Path(repo_root))
    except GitHooksError as error:
        print(f"live lanes: unknown ({error})")
        return
    print(live_lanes_text(live_lane_names(listing)))


def _lane_temporary_folder(root, feature, cache):
    """The lane temporary folder another tool made for this lane under the cache folder, or None when there is none to remove."""
    from nwcore.adapters.lane import worktree_git
    from nwcore.domain.storage.lane_temporary_folder import LaneTemporaryFolder
    from nwcore.domain.storage.project_folder import ProjectFolder

    project = ProjectFolder.of(worktree_git.common_directory(Path(root)))
    folder = LaneTemporaryFolder.for_lane(cache, project, feature)
    return folder if folder.path.exists() else None


def _effect_failure(args, step, why):
    command = f"nwdes lane {args.action} --repo-root {args.repo_root} --feature {args.feature}"
    match args.action:
        case "compose":
            how = (
                "Correct the cause in WHY; if git left a merge in progress, run git -C "
                f"{Path(args.repo_root) / args.lanes_root / args.feature} merge --abort; then rerun {command}."
            )
        case "integrate":
            how = (
                f"Correct the cause in WHY, then rerun {command} "
                f"--expected {args.expected} --candidate {args.candidate} with the same "
                "values; it continues from the observed state. If the rerun reports "
                f"TrunkMoved, run nwdes lane compose --repo-root {args.repo_root} "
                f"--feature {args.feature} and integrate with the two values it prints."
            )
        case "rekey":
            how = (
                f"Correct the cause in WHY, then rerun {command} --key {args.key}; "
                "it converges on the uninterrupted result."
            )
        case _:
            how = f"Correct the cause in WHY, then rerun {command}."
    _refusal((Defect("EffectFailed: " + step, why, how),))


def _git_failure(result, arguments, args):
    from nwcore.git.failure import failure_text
    from nwcore.git.git_run import GitNotRun

    if isinstance(result, GitNotRun) or result.code:
        _effect_failure(args, "git " + " ".join(arguments), failure_text(result))
        return True
    return False


def _lane_rekey_inputs(args, observed):
    lane = observed.get("lane", {})
    if not isinstance(lane, Mapping) or lane.get("path") != "worktree":
        return None
    root = str(Path(args.repo_root) / args.lanes_root / args.feature)
    local = argparse.Namespace(
        repo_root=root,
        project_root=root,
        global_config=None,
        configuration_reads=args.configuration_reads,
    )
    ports = _document_ports(local)
    scope = handoff.build_scope("Feature", args.feature).value
    tiers = tuple(
        ports.configuration(kind, scope) for kind in ("global", "repository", "feature")
    )
    destinations = resolve(tiers, scope)
    brand = _brand(ports)
    defects = tuple(destinations.defects if isinstance(destinations, Refused) else ())
    failures = []
    directory = readable_directory(tiers, scope)
    adr = document_directory(tiers, "adr")
    register = []
    if adr is not None:
        files = read_register_files(root, adr)
        if isinstance(files, Unreadable):
            failures.append(files)
            observed["register"] = UnavailableInput(
                Defect(
                    "InputUnreadable: " + files.path,
                    files.reason,
                    "Make the ADR register readable before retrying.",
                )
            )
        else:
            records = []
            for name, raw in files.value.items():
                if isinstance(raw, UnavailableInput):
                    records.append(
                        (parse_adr_filename(documents.ADR_SPECS, name).text, name, raw)
                    )
                    failures.append(
                        Unreadable(str(Path(root) / adr / name), raw.defect.why)
                    )
                    continue
                entry = read_adr(documents.ADR_SPECS, {name: raw}).value[0]
                register.append(entry)
                records.append((entry.key.text, entry.path, entry.body is not None))
            observed["register"] = tuple(records)
    observed["supersedes"] = {
        entry.key.text: [
            previous.key.text
            for previous in register
            if previous.status == "Superseded by " + entry.key.text
        ]
        for entry in register
    }
    previous = (
        ports.file(str(Path(root) / directory / "handoff.json"))
        if directory is not None
        else None
    )
    inspection = (
        handoff.inspect_handoff(previous) if isinstance(previous, bytes) else None
    )
    if isinstance(previous, Unreadable):
        failures.append(previous)
    observed["previous_ready"] = directory is not None and not isinstance(
        previous, Unreadable
    )
    confined = ports.confinement(
        (*readable_paths(tiers, scope), *((adr,) if adr is not None else ()))
    )
    if isinstance(confined, Refused):
        defects = (*defects, *confined.defects)
    return {
        "ports": ports,
        "destinations": destinations.value if isinstance(destinations, Built) else None,
        "inspection": inspection,
        "register": tuple(register),
        "brand": brand,
        "defects": defects,
        "failures": tuple(failures),
        "operational": configuration_failed(tiers),
    }
