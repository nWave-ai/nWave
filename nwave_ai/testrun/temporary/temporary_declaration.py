"""The ``temporary`` block of the tests declaration: where a test run's temporary folder goes, and how much memory it needs.

Pure. The block is read from the same configuration as the rest of the tests declaration. It is strict: a key it does not
know, or a value it cannot use, is a defect named with its key. An absent block is the built-in placement: RAM, the RAM
folder /dev/shm, a floor of 2048 MiB, and a cap of 1024 MiB on the RAM a run holds there.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwave_ai.testrun.temporary.placement_mode import Placement


if TYPE_CHECKING:
    from collections.abc import Mapping


DEFAULT_RAM_FOLDER = "/dev/shm"
DEFAULT_MIN_FREE_MIB = 2048
DEFAULT_MAX_RAM_MIB = 1024
_KEYS = ("placement", "ram_folder", "min_free_mib", "max_ram_mib")


@dataclass(frozen=True)
class TemporaryDeclaration:
    """The declared placement, the RAM folder a RAM placement uses, the floor in mebibytes it must meet, and the cap in
    mebibytes on the RAM the run holds there."""

    placement: Placement = Placement.RAM
    ram_folder: str = DEFAULT_RAM_FOLDER
    min_free_mib: int = DEFAULT_MIN_FREE_MIB
    max_ram_mib: int = DEFAULT_MAX_RAM_MIB


def parse_temporary(block: object) -> tuple[TemporaryDeclaration, tuple[str, ...]]:
    """The declared temporary block and every defect in it, named by its key; the built-in values stand for a defect."""
    default = TemporaryDeclaration()
    if block is None:
        return default, ()
    if type(block) is not dict:
        return default, (f"tests.temporary must be an object, got {_shown(block)}",)
    defects = [
        f"tests.temporary.{key} is not a known key (known: {', '.join(_KEYS)})"
        for key in block
        if key not in _KEYS
    ]
    placement, placement_defects = _placement(block, default.placement)
    folder, folder_defects = _folder(block, default.ram_folder)
    floor, floor_defects = _floor(block, default.min_free_mib)
    cap, cap_defects = _cap(block, default.max_ram_mib)
    defects.extend((*placement_defects, *folder_defects, *floor_defects, *cap_defects))
    if defects:
        return default, tuple(defects)
    return TemporaryDeclaration(placement, folder, floor, cap), ()


def _placement(
    block: Mapping[str, object], default: Placement
) -> tuple[Placement, tuple[str, ...]]:
    if "placement" not in block:
        return default, ()
    value = block["placement"]
    for choice in Placement:
        if value == choice.value:
            return choice, ()
    return default, (
        f"tests.temporary.placement must be 'ram' or 'disk', got {_shown(value)}",
    )


def _folder(block: Mapping[str, object], default: str) -> tuple[str, tuple[str, ...]]:
    if "ram_folder" not in block:
        return default, ()
    value = block["ram_folder"]
    if type(value) is str and value.startswith("/"):
        return value, ()
    return default, (
        f"tests.temporary.ram_folder must be an absolute folder path, got {_shown(value)}",
    )


def _floor(block: Mapping[str, object], default: int) -> tuple[int, tuple[str, ...]]:
    if "min_free_mib" not in block:
        return default, ()
    value = block["min_free_mib"]
    if type(value) is int and value >= 0:
        return value, ()
    return default, (
        f"tests.temporary.min_free_mib must be a whole number of mebibytes, 0 or more, got {_shown(value)}",
    )


def _cap(block: Mapping[str, object], default: int) -> tuple[int, tuple[str, ...]]:
    if "max_ram_mib" not in block:
        return default, ()
    value = block["max_ram_mib"]
    if type(value) is int and value > 0:
        return value, ()
    return default, (
        f"tests.temporary.max_ram_mib must be a whole number of mebibytes above 0, got {_shown(value)}",
    )


def _shown(value: object) -> str:
    text = repr(value)
    return text if len(text) <= 60 else text[:57] + "..."
