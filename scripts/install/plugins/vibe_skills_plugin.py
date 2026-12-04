"""Plugin for installing nWave's public skills for Mistral Vibe.

Vibe reads a user skill from ``<vibe home>/skills/<name>/SKILL.md`` (``~/.vibe`` unless ``VIBE_HOME`` is set); the
SKILL.md format is Claude Code's. Every skill a user can invoke is also a Vibe slash command, so the wave skills
(``nw-deliver``, ``nw-design`` ...) are reached as ``/nw-deliver`` with no separate commands install. The public skills
are the same selection the Devin and Copilot installs make, copied with their host paths rewritten.

Vibe also reads ``~/.agents/skills/`` (where the Codex install writes), after this root.

The folder policy (manifest ownership, foreign-collision refusal, staging and swap, uninstall, verify) is shared with
the Devin and Copilot plugins in public_skill_folders; this plugin owns only Vibe's folder.
"""

from __future__ import annotations

from scripts.install.plugins.base import (
    InstallationPlugin,
    InstallContext,
    PluginResult,
)
from scripts.install.plugins.public_skill_folders import (
    install_public_skill_folders,
    uninstall_public_skill_folders,
    verify_public_skill_folders,
)
from scripts.shared.install_paths import vibe_skills_dir


class VibeSkillsPlugin(InstallationPlugin):
    """Plugin for installing nWave skills into Vibe's user skills folder."""

    def __init__(self) -> None:
        super().__init__(name="vibe-skills", priority=37)

    def install(self, context: InstallContext) -> PluginResult:
        """Install public skills into <vibe home>/skills/."""
        return install_public_skill_folders(
            context,
            vibe_skills_dir(),
            plugin_name=self.name,
            host="vibe",
            label="Vibe",
        )

    def uninstall(self, context: InstallContext) -> PluginResult:
        """Uninstall only manifest-owned Vibe skills; everything else stays."""
        return uninstall_public_skill_folders(
            context, vibe_skills_dir(), plugin_name=self.name, label="Vibe"
        )

    def verify(self, context: InstallContext) -> PluginResult:
        """Verify manifest-listed Vibe skill trees exist and are not symlinks."""
        return verify_public_skill_folders(
            context, vibe_skills_dir(), plugin_name=self.name, label="Vibe"
        )
