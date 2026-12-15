"""Filesystem effects implementing the pure write plan, one atomic rename per Write."""

import shutil
import stat
from pathlib import Path

from nwcore.adapters.lane.lanes_exclude import (
    EXCLUDE_FILE,
    ensure_info_folder,
    ensure_lanes_excluded,
)
from nwcore.domain.documents.adr.filename import (
    parse_adr_filename,
    parse_released_filename,
)
from nwcore.domain.documents.adr.read_register import read_adr
from nwcore.domain.documents.output_set import OutputSet
from nwcore.domain.documents.plan_writes import plan_writes
from nwcore.domain.documents.write import Write
from nwcore.domain.schema.unavailable_input import UnavailableInput
from nwcore.paths.local_path import local_path
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built
from nwdes.documents import ADR_SPECS
from nwdes.shell.document_store import read_document, store_document
from nwdes.shell.ports import IOFailure, Missing, Unreadable, WriteResult


def read_file(path):
    return read_document(Path(path))


def real_place(root, directory):
    """The real path of a repository folder as segments below the repository root, None when it leaves the repository.

    Symlinks and '..' are resolved on the disk, so the segments name the folder a document would really land in.
    """
    base = Path(root).resolve()
    try:
        return (base / directory).resolve().relative_to(base).parts
    except ValueError:
        return None


def check_paths(root, paths):
    base = Path(root)
    prefixes = dict.fromkeys(
        base.joinpath(*parts[:index])
        for path in paths
        for parts in (Path(path).parts,)
        for index in range(1, len(parts) + 1)
    )
    return checked(
        None,
        (
            Defect(
                f"DestinationInvalid: {prefix.relative_to(base)}",
                f"Path crosses symlink {prefix}.",
                "Choose a repository-relative destination without symlinks.",
            )
            for prefix in prefixes
            if prefix.is_symlink()
        ),
    )


def read_register_files(root, directory):
    folder = Path(root) / directory
    try:
        paths = tuple(sorted(folder.iterdir()))
    except FileNotFoundError:
        return Built({})
    except OSError as error:
        return Unreadable(str(folder), str(error))
    files = {}
    for path in paths:
        if parse_adr_filename(ADR_SPECS, path.name) is not None:
            raw = read_file(path)
            files[path.name] = (
                raw
                if isinstance(raw, bytes)
                else UnavailableInput(
                    Defect(
                        f"InputUnreadable: {path}",
                        raw.reason,
                        "Make this ADR file readable before retrying.",
                    )
                )
            )
    return Built(files)


def read_released_keys(root, directory):
    """The keys the register folder holds a reservation file for; none when the folder cannot be listed."""
    try:
        names = tuple((Path(root) / directory).iterdir())
    except OSError:
        return ()
    keys = (parse_released_filename(ADR_SPECS, path.name) for path in names)
    return tuple(sorted(key.text for key in keys if key is not None))


def read_register(root, directory):
    result = read_register_files(root, directory)
    if isinstance(result, Unreadable):
        return result
    for name, raw in result.value.items():
        if isinstance(raw, UnavailableInput):
            return Unreadable(str(Path(root) / directory / name), raw.defect.why)
    return read_adr(ADR_SPECS, result.value)


def write_outputs(root: str, outputs: OutputSet):
    existing = {}
    for output in outputs.outputs:
        path = Path(root) / output.path
        if not path.is_file():
            existing[output.path] = None
            continue
        found = read_document(path)
        if isinstance(found, Unreadable):
            return IOFailure((output.path,), found.reason)
        existing[output.path] = None if isinstance(found, Missing) else found
    plan = plan_writes(outputs, existing)
    reported = []
    for index, step in enumerate(plan):
        if not isinstance(step, Write):
            reported.append(("UNCHANGED", step.path))
            continue
        path = Path(root) / step.path
        try:
            store_document(path, step.data)
        except OSError as error:
            return IOFailure(
                tuple(remaining.path for remaining in plan[index:]), str(error)
            )
        reported.append(("WROTE", step.path))
    return WriteResult(tuple(reported))


def ensure_exclude(root, lane_path):
    """Excludes the folder that holds the lane at lane_path, a root-relative POSIX path, so no lane worktree shows as
    untracked in the main checkout. The folder is the one lanes.root names; the rule is nwcore's, shared with nwexpress."""
    failure = ensure_info_folder(Path(root))
    if failure is not None:
        return IOFailure((str(Path(root) / ".git/info"),), failure)
    error = ensure_lanes_excluded(Path(root), lane_path)
    if error is not None:
        return IOFailure((str(Path(root) / EXCLUDE_FILE),), str(error))
    return Built(None)


def remove_paths(root, paths):
    try:
        base = Path(root).resolve()
    except (OSError, RuntimeError) as error:
        return IOFailure(paths, str(error))
    reported = []
    for index, relative in enumerate(paths):
        if not local_path(relative.rstrip("/")):
            return IOFailure(
                paths[index:],
                "Removal requires a confined repository-relative path: " + relative,
            )
        path = base / relative
        try:
            if not path.parent.resolve().is_relative_to(base):
                return IOFailure(
                    paths[index:], "Removal crosses an external symlink: " + relative
                )
            if stat.S_ISDIR(path.lstat().st_mode):
                shutil.rmtree(path)
            else:
                path.unlink()
            reported.append(("REMOVED", relative))
        except (OSError, RuntimeError) as error:
            return IOFailure(paths[index:], str(error))
    return WriteResult(tuple(reported))
