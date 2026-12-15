"""Plugin for installing nWave skills into OMP's native SKILL.md format.

OMP discovers skills at <config-root>/agent/skills/<name>/SKILL.md (one
level, non-recursive; native provider, highest priority). ``description``
frontmatter is REQUIRED for native discovery -- every nWave skill carries
one. Unknown frontmatter keys are preserved as opaque metadata by OMP's
conventional scanners, so the skill body is copied verbatim except for host
path rewrites; ``disable-model-invocation`` is honored natively.

Why the OMP-native route rather than the shared ``$HOME/.agents/skills``
tree (the "no second copy" question): that tree is owned by
CodexSkillsPlugin under a strict single-writer manifest that REFUSES
foreign ``nw-*`` directories, so a second writer there can neither install
nor uninstall safely. The shared-consumer reuse condition therefore fails,
and each host keeps its own manifest-owned copy.

The install writes the public skills and the nw-express command skill through
the folder policy shared with the Devin and Copilot hosts (public_skill_folders:
manifest ownership, foreign-collision refusal, staging and swap); this plugin
adds OMP's profile guard and its directory. Ownership is manifest-driven: only
names recorded in this plugin's ``.nwave-manifest.json`` are ever replaced or
pruned; a foreign or user-created ``nw-*`` directory is refused as a collision,
never adopted, and non-``nw-`` entries (the user's own skills, including
personal symlinks such as ``personal-agent``) are outside this plugin's glob
and untouched by construction. Uninstall and verify read that manifest, so they
know every skill the install wrote, nw-express included.
"""

import shutil
from pathlib import Path

from scripts.install.plugins.base import (
    InstallationPlugin,
    InstallContext,
    PluginResult,
)
from scripts.install.plugins.omp_common import require_default_profile
from scripts.install.plugins.public_skill_folders import (
    MANIFEST_FILENAME as _MANIFEST_FILENAME,
)
from scripts.install.plugins.public_skill_folders import (
    find_skills_source as _find_skills_source,
)
from scripts.install.plugins.public_skill_folders import (
    install_public_skill_folders,
)
from scripts.install.plugins.public_skill_folders import (
    read_manifest as _read_manifest,
)
from scripts.shared.install_paths import omp_skills_dir


class OmpSkillsPlugin(InstallationPlugin):
    """Plugin for installing nWave skills into OMP native format."""

    def __init__(self) -> None:
        super().__init__(name="omp-skills", priority=36)

    def install(self, context: InstallContext) -> PluginResult:
        """Install public skills from nWave/skills/ and nw-express into OMP's native tree.

        Refuses a named OMP profile first; then the shared folder policy
        copies each public skill directory verbatim (OMP preserves unknown
        frontmatter keys), renders nw-express from its one source, rewrites
        host paths in SKILL.md bodies and records the names in the manifest.
        A previous manifest's names are replaced clean-then-write, foreign
        ``nw-*`` directories are refused, and symlinks are never traversed or
        replaced.
        """
        try:
            require_default_profile()
        except ValueError as e:
            context.logger.error(f"  ❌ OMP skills install refused: {e}")
            return PluginResult(
                success=False,
                plugin_name=self.name,
                message=f"OMP skills installation refused: {e}",
                errors=[str(e)],
            )

        return install_public_skill_folders(
            context,
            omp_skills_dir(),
            plugin_name=self.name,
            host="omp",
            label="OMP",
        )

    def uninstall(self, context: InstallContext) -> PluginResult:
        """Uninstall only manifest-owned OMP skills; everything else stays."""
        try:
            require_default_profile()
        except ValueError as e:
            context.logger.error(f"  ❌ OMP skills uninstall refused: {e}")
            return PluginResult(
                success=False,
                plugin_name=self.name,
                message=f"OMP skills uninstallation refused: {e}",
                errors=[str(e)],
            )

        try:
            context.logger.info("  🗑️ Uninstalling OMP skills...")
            target_dir = omp_skills_dir()
            manifest = _read_manifest(target_dir)
            if manifest is None:
                context.logger.info("  ⏭️ No OMP skills manifest found, skipping")
                return PluginResult(
                    success=True,
                    plugin_name=self.name,
                    message="No OMP skills to uninstall (no manifest found)",
                )

            names = manifest.get("installed_skills", [])
            removed = 0
            for name in names:
                if not (isinstance(name, str) and Path(name).name == name):
                    continue
                skill_dir = target_dir / name
                if skill_dir.is_symlink() or not skill_dir.is_dir():
                    continue
                shutil.rmtree(skill_dir)
                removed += 1

            manifest_path = target_dir / _MANIFEST_FILENAME
            if manifest_path.exists():
                manifest_path.unlink()

            context.logger.info(f"  🗑️ Removed {removed} OMP skills")
            return PluginResult(
                success=True,
                plugin_name=self.name,
                message=f"OMP skills uninstalled ({removed} removed)",
            )
        except Exception as e:
            context.logger.error(f"  ❌ Failed to uninstall OMP skills: {e}")
            return PluginResult(
                success=False,
                plugin_name=self.name,
                message=f"OMP skills uninstallation failed: {e!s}",
                errors=[str(e)],
            )

    def verify(self, context: InstallContext) -> PluginResult:
        """Verify manifest-listed OMP skill trees exist and are not symlinks."""
        try:
            context.logger.info("  🔍 Verifying OMP skills...")
            target_dir = omp_skills_dir()
            manifest = _read_manifest(target_dir)
            source = _find_skills_source(context)
            if manifest is None and source is None:
                return PluginResult(
                    success=True,
                    plugin_name=self.name,
                    message="No OMP skills configured (nothing to verify)",
                )
            if manifest is None:
                return PluginResult(
                    success=False,
                    plugin_name=self.name,
                    message="OMP skills manifest missing after install",
                    errors=[f"No {_MANIFEST_FILENAME} under {target_dir}"],
                )
            missing = []
            for name in manifest.get("installed_skills", []):
                skill_dir = target_dir / str(name)
                skill_file = skill_dir / "SKILL.md"
                if skill_dir.is_symlink() or skill_file.is_symlink():
                    missing.append(f"{name} (symlink)")
                elif not skill_file.is_file():
                    missing.append(name)
            if missing:
                return PluginResult(
                    success=False,
                    plugin_name=self.name,
                    message=f"OMP skills verification failed ({len(missing)} missing)",
                    errors=[f"missing or invalid: {', '.join(missing)}"],
                )
            count = len(manifest.get("installed_skills", []))
            return PluginResult(
                success=True,
                plugin_name=self.name,
                message=f"OMP skills verified ({count} present)",
            )
        except Exception as e:
            return PluginResult(
                success=False,
                plugin_name=self.name,
                message=f"OMP skills verification failed: {e!s}",
                errors=[str(e)],
            )
