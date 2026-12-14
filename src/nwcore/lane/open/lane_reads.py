"""The reads a lane open asks for, one at a time, in the order its decisions need them.

The planner (plan_lane_open) calls a read only after every refusal that the earlier reads can decide has been ruled out.
Each method returns the fact it read, or the refusal the read itself produced. The system adapter is SystemLaneReads in
system_ports; the planner knows the port only by this protocol, so it runs on any adapter that answers the same questions.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.storage.policy import StoragePolicy
    from nwcore.lane.open.lane_refused import LaneRefused
    from nwcore.lane.open.storage_facts import StorageFacts


class LaneReads(Protocol):
    def commit(self, revision: str | None) -> str | None: ...

    def destination_exists(self, destination: Path) -> bool: ...

    def storage_policy(self) -> StoragePolicy | LaneRefused: ...

    def volume(self, target: Path, policy: StoragePolicy) -> StorageFacts: ...

    def free_bytes(self, target: Path) -> int: ...

    def lane_folder(self, name: object) -> Path | None: ...

    def folder_exists(self, folder: Path) -> bool: ...

    def legacy_lines(self, name: str) -> tuple[str, ...]: ...

    def hooks_path_refusal(self) -> LaneRefused | None: ...

    def guard_refusal(self) -> LaneRefused | None: ...

    def hooks_before(self) -> tuple[bytes | None, ...] | LaneRefused: ...

    def legacy_overwrite_refusal(self) -> LaneRefused | None: ...

    def counted_lanes(self, trunk: str) -> tuple | LaneRefused: ...
