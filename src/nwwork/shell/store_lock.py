"""The store lock: an atomic mkdir of <store>/.lock, held by one writer at a time.

A lock is never broken automatically. A held or stale lock refuses the write and names the exact
directory, which its owner removes once no writer runs. The owner file inside the lock records the
process and the time of the acquisition, for the person who has to decide that the lock is stale.
"""

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused


OWNER_FILE = "owner.json"


@dataclass(frozen=True)
class LockHandle:
    directory: Path


def acquire(store: Path) -> Built[LockHandle] | Refused:
    lock = store / ".lock"
    try:
        store.mkdir(parents=True, exist_ok=True)
        lock.mkdir()
    except FileExistsError:
        return refuse(
            f"StoreLocked: {lock}",
            "Another nwwork writer holds the store, or a writer stopped without releasing it. A lock is never broken automatically, because a second writer would lose a change.",
            f"Wait for the other writer to finish and run the command again. If no nwwork process runs, remove the directory {lock} and run the command again.",
        )
    except OSError as error:
        return refuse(
            f"StoreUnavailable: {store}",
            f"The store folder could not be prepared: {error}.",
            "Make the store folder writable, then run the command again.",
        )
    owner = {"pid": os.getpid(), "acquired_at": round(time.time(), 3)}
    try:
        (lock / OWNER_FILE).write_text(
            json.dumps(owner, sort_keys=True) + "\n", encoding="utf-8"
        )
    except OSError as error:
        lock.rmdir()
        return refuse(
            f"StoreUnavailable: {lock}",
            f"The lock owner could not be recorded: {error}.",
            "Make the store folder writable, then run the command again.",
        )
    return Built(LockHandle(lock))


def release(handle: LockHandle) -> Built[None] | Refused:
    try:
        (handle.directory / OWNER_FILE).unlink(missing_ok=True)
        handle.directory.rmdir()
    except OSError as error:
        return refuse(
            f"StoreLockNotReleased: {handle.directory}",
            f"The lock could not be removed: {error}.",
            f"Remove the directory {handle.directory} by hand once no writer runs.",
        )
    return Built(None)
