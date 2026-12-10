"""The storage policy: the minimum free GiB a volume keeps and the file systems that may not hold scratch.

Values only. The minimum free GiB default is the catalog's (nwcore.domain.rigor.storage_limit) and reaches this module as a
value; the forbidden types keep their defaults below. Every one of them is overridden by a key of the same name in the
configuration. The threshold alone has a command lever: the flag of the verb, which wins over every tier (ADR-CORE-003 D1.4).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.domain.storage.keys import (
    STORAGE_FORBIDDEN_FILESYSTEMS,
    STORAGE_FORBIDDEN_SOURCES,
    STORAGE_MIN_FREE,
)


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.domain.rigor.storage_limit import StorageLimit


GIB = 1 << 30
DEFAULT_FORBIDDEN_FILESYSTEMS = ("tmpfs", "ramfs")
DEFAULT_FORBIDDEN_SOURCES = ("/dev/zram",)


@dataclass(frozen=True)
class StoragePolicy:
    min_free_gib: int
    forbidden_filesystems: frozenset[str]
    forbidden_sources: tuple[str, ...]


def below_minimum_free(free_bytes: int, policy: StoragePolicy) -> bool:
    """True when the free bytes are strictly below the policy's minimum, counted in whole GiB."""
    return free_bytes < policy.min_free_gib * GIB


def resolve_policy(
    project: Mapping[str, object],
    global_: Mapping[str, object],
    storage: StorageLimit,
    command_min_free_gib: int | None = None,
) -> StoragePolicy:
    """The policy one command uses: the command's threshold when its flag gives one, else the repository tier, then the
    global tier, then the catalog's default. A key a tier sets replaces the same key of the tier below it."""
    return StoragePolicy(
        min_free_gib=_threshold(
            project, global_, storage.default_min_free_gib, command_min_free_gib
        ),
        forbidden_filesystems=frozenset(
            _strings(
                _first(
                    "forbidden_filesystems",
                    project,
                    global_,
                    default=DEFAULT_FORBIDDEN_FILESYSTEMS,
                ),
                STORAGE_FORBIDDEN_FILESYSTEMS,
            )
        ),
        forbidden_sources=tuple(
            _strings(
                _first(
                    "forbidden_sources",
                    project,
                    global_,
                    default=DEFAULT_FORBIDDEN_SOURCES,
                ),
                STORAGE_FORBIDDEN_SOURCES,
            )
        ),
    )


def _first(
    key: str,
    project: Mapping[str, object],
    global_: Mapping[str, object],
    *,
    default: object,
) -> object:
    if key in project:
        return project[key]
    if key in global_:
        return global_[key]
    return default


def _threshold(
    project: Mapping[str, object],
    global_: Mapping[str, object],
    default_min_free_gib: int,
    command_min_free_gib: int | None,
) -> int:
    if command_min_free_gib is not None:
        if isinstance(command_min_free_gib, bool) or not isinstance(
            command_min_free_gib, int
        ):
            raise ValueError(
                f"the --min-free-gib flag of {STORAGE_MIN_FREE} {command_min_free_gib!r} is not a whole number of GiB"
            )
        return _whole(
            command_min_free_gib, f"the --min-free-gib flag of {STORAGE_MIN_FREE}"
        )
    value = _first("min_free_gib", project, global_, default=default_min_free_gib)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{STORAGE_MIN_FREE} {value!r} is not a whole number of GiB")
    return _whole(value, STORAGE_MIN_FREE)


def _whole(value: int, name: str) -> int:
    if value < 0:
        raise ValueError(
            f"{name} {value} is negative; it must be a whole number of GiB"
        )
    return value


def _strings(value: object, name: str) -> list[str]:
    if not isinstance(value, (list, tuple)) or not all(
        isinstance(item, str) for item in value
    ):
        raise ValueError(f"{name} must be a list of strings")
    return list(value)
