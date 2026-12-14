"""The driven port of the skills a plugin puts in a host: what the host holds, the write of an install plan (which refuses, naming the path, when the host changed after the plan was decided), a read of the files, and the removal.

One adapter exists, for Claude Code. Every path a method takes or returns is relative to the skills folder of the host and has the
form SKILL-FOLDER/FILE, so no caller names a place outside it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from nwexpress.domain.plugin_source.host_skills_view import HostSkillsView
    from nwexpress.domain.plugin_source.refused_change import RefusedChange
    from nwexpress.domain.plugin_source.skill_install_plan import SkillInstallPlan
    from nwexpress.domain.plugin_source.skill_receipt import SkillReceipt


class HostSkills(Protocol):
    def view(self, plugin: str, skills: tuple[str, ...]) -> HostSkillsView: ...

    def refusal(self) -> str | None: ...

    def install(self, plan: SkillInstallPlan) -> RefusedChange | None: ...

    def receipt_of(self, plugin: str) -> SkillReceipt | None: ...

    def found(self, paths: tuple[str, ...]) -> dict[str, bytes | None]: ...

    def left_aside(self, plugin: str) -> tuple[str, ...]: ...

    def remove(self, plugin: str, paths: tuple[str, ...]) -> tuple[str, ...]: ...
