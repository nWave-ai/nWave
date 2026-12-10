"""The storage threshold the catalog holds: the free GiB a volume keeps when no tier states one."""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.domain.rigor.limits_refusal import LimitsRefusal
from nwcore.result.outcome import Built, Refused


@dataclass(frozen=True)
class StorageLimit:
    default_min_free_gib: int

    @classmethod
    def from_section(cls, section: object) -> Built[StorageLimit] | Refused:
        if type(section) is not dict:
            return LimitsRefusal.damaged("the storage section is not a JSON object")
        if "min_free_gib" not in section:
            return LimitsRefusal.damaged("the key storage.min_free_gib is missing")
        entry = section["min_free_gib"]
        if type(entry) is not dict or "default" not in entry:
            return LimitsRefusal.damaged(
                "the key storage.min_free_gib.default is missing"
            )
        value = entry["default"]
        if type(value) is not int or value < 0:
            return LimitsRefusal.damaged(
                "storage.min_free_gib.default is not a whole number of GiB"
            )
        return Built(cls(value))
