"""What the host holds that an install must know before it writes: whether the folder exists, which skill folders are there with the sha256 of each of their files, and the receipt of the plugin."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwexpress.domain.plugin_source.skill_receipt import SkillReceipt


@dataclass(frozen=True)
class HostSkillsView:
    host_folder_exists: bool
    existing_skill_folders: frozenset[str]
    file_digests: Mapping[str, str]
    receipt: SkillReceipt | None
    skills_folder: str
    refusal: str | None = None
