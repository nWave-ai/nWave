"""
Plugin for installing nWave Skills into OpenCode's SKILL.md format.

OpenCode expects skills at: ~/.config/opencode/skills/{skill-name}/SKILL.md
Each skill lives in its own directory with a single SKILL.md file.

When a skill name appears in multiple agent groups (e.g. critique-dimensions
exists in software-crafter, agent-builder, etc.), the skill directory is
prefixed with the agent group name to avoid collisions.

A manifest file (.nwave-manifest.json) tracks which skills nWave installed,
so uninstall() can remove only nWave skills without touching user-created ones.
"""

import json
import re
import shutil
import tempfile
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from scripts.install.plugins.base import (
    InstallationPlugin,
    InstallContext,
    PluginResult,
)
from scripts.install.plugins.opencode_common import (
    opencode_config_dir,
    remove_manifest_owned_assets,
)
from scripts.shared.agent_catalog import load_public_agents
from scripts.shared.express_command_skill import express_skill_entry
from scripts.shared.platform_contracts import OPENCODE_SKILL_FORBIDDEN_FIELDS
from scripts.shared.skill_distribution import (
    SKILL_COPY_IGNORED,
    SkillEntry,
    enumerate_skills,
    filter_public_skills,
    list_copy_files,
)
from scripts.shared.skill_path_rewrite import rewrite_host_paths


_MANIFEST_FILENAME = ".nwave-manifest.json"
_SKILL_NAME_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_FRONTMATTER_NAME_PATTERN = re.compile(r"^(name:\s*).+$", re.MULTILINE)
_MAX_SKILL_NAME_LENGTH = 64


def _opencode_skills_dir() -> Path:
    """Return the OpenCode skills target directory.

    Returns:
        Path to ~/.config/opencode/skills/
    """
    return opencode_config_dir() / "skills"


def _find_skills_source(context: InstallContext) -> Path | None:
    """Locate the skills source directory from dist or project layout.

    Args:
        context: InstallContext with framework_source and project_root

    Returns:
        Path to the skills source directory, or None if not found
    """
    dist_skills = context.framework_source / "skills" / "nw"
    if dist_skills.exists():
        return dist_skills

    project_skills = context.project_root / "nWave" / "skills"
    if project_skills.exists():
        return project_skills

    return None


def _detect_duplicate_names(
    entries: list[SkillEntry],
) -> set[str]:
    """Find skill names that appear more than once.

    In the flat layout (nw-* directories), names are globally unique so
    this returns an empty set. For the old hierarchical layout, different
    agents can have skills with the same stem name.

    Args:
        entries: List of SkillEntry(name, source_path)

    Returns:
        Set of skill names that have collisions
    """
    name_counts = Counter(entry.name for entry in entries)
    return {name for name, count in name_counts.items() if count > 1}


def _resolve_target_name(
    agent_name: str,
    skill_name: str,
    duplicate_names: set[str],
) -> str:
    """Compute the target directory name for a skill, prefixing if needed.

    Args:
        agent_name: Agent group name (e.g. 'software-crafter')
        skill_name: Skill name without extension (e.g. 'critique-dimensions')
        duplicate_names: Set of skill names that collide across groups

    Returns:
        Resolved directory name (e.g. 'software-crafter-critique-dimensions'
        for duplicates, or 'tdd-methodology' for unique names)
    """
    if skill_name in duplicate_names:
        return f"{agent_name}-{skill_name}"
    return skill_name


def _validate_skill_name(name: str) -> bool:
    """Validate a skill name against OpenCode's naming requirements.

    OpenCode requires: ^[a-z0-9]+(-[a-z0-9]+)*$ with max 64 chars.

    Args:
        name: Skill directory name to validate

    Returns:
        True if the name is valid
    """
    return (
        len(name) <= _MAX_SKILL_NAME_LENGTH
        and _SKILL_NAME_PATTERN.match(name) is not None
    )


def _rewrite_frontmatter_name(content: str, new_name: str) -> str:
    """Replace the name field in YAML frontmatter with a new value.

    OpenCode uses the frontmatter name: field to identify skills, not the
    directory name. When a skill is prefixed to avoid collisions, the
    frontmatter must match.

    Args:
        content: Full file content with YAML frontmatter
        new_name: The new skill name to set

    Returns:
        Content with the name: field updated
    """
    return _FRONTMATTER_NAME_PATTERN.sub(rf"\g<1>{new_name}", content, count=1)


def _strip_forbidden_fields(content: str) -> str:
    """Remove Claude Code-only frontmatter fields from skill content.

    Strips YAML frontmatter fields listed in OPENCODE_SKILL_FORBIDDEN_FIELDS.
    Only operates within the frontmatter block (between --- delimiters).
    Body content is never modified.

    Args:
        content: Full skill file content with YAML frontmatter

    Returns:
        Content with forbidden fields removed from frontmatter
    """
    if not content.startswith("---"):
        return content

    end_index = content.index("---", 3)
    frontmatter = content[4:end_index]
    body = content[end_index:]

    filtered_lines = [
        line
        for line in frontmatter.splitlines(keepends=True)
        if not any(
            line.startswith(f"{field}:") for field in OPENCODE_SKILL_FORBIDDEN_FIELDS
        )
    ]

    return "---\n" + "".join(filtered_lines) + body


def _write_manifest(
    target_dir: Path,
    installed_skill_names: list[str],
    support_files: dict[str, list[str]],
) -> None:
    """Write the manifest tracking nWave-installed skills and their support files.

    Args:
        target_dir: OpenCode skills directory
        installed_skill_names: List of installed skill directory names
        support_files: Per installed skill, its support files relative to its folder
    """
    manifest = {
        "installed_skills": sorted(installed_skill_names),
        "support_files": {
            name: sorted(support_files[name]) for name in sorted(support_files)
        },
        "version": "1.0",
    }
    manifest_path = target_dir / _MANIFEST_FILENAME
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def _read_manifest(target_dir: Path) -> dict | None:
    """Read the manifest file if it exists.

    Args:
        target_dir: OpenCode skills directory

    Returns:
        Parsed manifest dict, or None if not found
    """
    manifest_path = target_dir / _MANIFEST_FILENAME
    if not manifest_path.exists():
        return None
    return json.loads(manifest_path.read_text(encoding="utf-8"))


class _PlannedSkill(NamedTuple):
    """One skill that install writes: its source entry and its OpenCode name."""

    entry: SkillEntry
    target_name: str


def _plan_skill_targets(
    context: InstallContext, skills_source: Path, express_staging: Path
) -> tuple[list[_PlannedSkill], list[str]]:
    """Return the public skills to install with their target names, and the skipped.

    Install and verify share this plan so both see the same skills and names.

    Args:
        context: InstallContext with project_root and dev_mode
        skills_source: Directory holding the nw-* skill folders
        express_staging: Directory the nw-express skill is rendered into (purged first)

    Returns:
        Tuple of (planned skills, skipped descriptions for invalid names)
    """
    public_agents = (
        set()
        if context.dev_mode
        else load_public_agents(context.project_root / "nWave")
    )

    # Build ownership map for flat namespace filtering (ADR-003)
    from scripts.shared.agent_catalog import build_ownership_map

    agents_dir = context.project_root / "nWave" / "agents"
    ownership_map = build_ownership_map(agents_dir) if agents_dir.exists() else {}

    # User-invocable command skills (e.g. the wave skills) are public
    # even without an owning agent; the Claude and Codex call sites
    # resolve them the same way.
    from scripts.shared.agent_catalog import detect_command_skills

    command_skills = set() if context.dev_mode else detect_command_skills(skills_source)

    entries = enumerate_skills(skills_source)
    entries = filter_public_skills(
        entries, public_agents, ownership_map, command_skills
    )
    # nw-express is a command skill rendered from nWave/tasks/nw/express.md,
    # not a folder of the skills source; every other host adds it the same way.
    express_entry = express_skill_entry(context.project_root / "nWave", express_staging)
    if express_entry is not None:
        entries.append(express_entry)
    duplicate_names = _detect_duplicate_names(entries)

    planned: list[_PlannedSkill] = []
    skipped: list[str] = []
    for entry in entries:
        # For hierarchical layout, derive agent name from parent dir
        agent_name = entry.source_path.parent.name
        resolved_name = _resolve_target_name(agent_name, entry.name, duplicate_names)
        if not _validate_skill_name(resolved_name):
            skipped.append(f"{entry.name} -> {resolved_name} (invalid OpenCode name)")
            continue
        planned.append(_PlannedSkill(entry, resolved_name))
    return planned, skipped


def _missing_support_files(
    target_dir: Path,
    skill_name: str,
    inventory: dict[str, list[str]],
) -> list[str]:
    """Return one error per recorded support file of a skill absent from the install.

    The inventory is what install wrote to the manifest; SKILL.md is checked
    separately through the manifest's installed_skills list.
    """
    if skill_name not in inventory:
        return [
            f"{skill_name} has no support-file record in the manifest: re-run the "
            "OpenCode installer to record it"
        ]
    installed_dir = target_dir / skill_name
    return [
        f"{skill_name}/{relative} not found: the installed skill is incomplete; "
        "re-run the OpenCode installer to copy the whole folder"
        for relative in inventory[skill_name]
        if not (installed_dir / relative).is_file()
    ]


class OpenCodeSkillsPlugin(InstallationPlugin):
    """Plugin for installing nWave Skills into OpenCode's SKILL.md format."""

    def __init__(self):
        """Initialize OpenCode skills plugin with name and priority."""
        super().__init__(name="opencode-skills", priority=36)

    def install(self, context: InstallContext) -> PluginResult:
        """Install skills from nWave/skills/ as OpenCode SKILL.md files.

        Transforms each source skill file into the OpenCode directory layout:
        source: nWave/skills/{agent}/{skill}.md
        target: ~/.config/opencode/skills/{resolved-name}/SKILL.md

        Skills with duplicate names across agent groups are prefixed with
        the agent group name. A manifest tracks installed skills for safe
        uninstallation.

        Args:
            context: InstallContext with shared installation utilities

        Returns:
            PluginResult indicating success or failure
        """
        # The nw-express command skill is rendered from its one source into a
        # temporary directory that the finally removes even when the install fails.
        express_staging = Path(tempfile.mkdtemp(prefix="nwave-dynamic-skill-"))
        try:
            context.logger.info("  \U0001f4e6 Installing OpenCode skills...")

            skills_source = _find_skills_source(context)
            if skills_source is None:
                context.logger.info(
                    "  \u23ed\ufe0f No skills directory found, skipping"
                )
                return PluginResult(
                    success=True,
                    plugin_name=self.name,
                    message="No skills to install (source directory not found)",
                )

            # Plan every target and render nw-express BEFORE anything is
            # removed: a command file that cannot be rendered then refuses the
            # install and leaves the previous one intact. The other skills are
            # copied after the removal, as before.
            planned, skipped = _plan_skill_targets(
                context, skills_source, express_staging
            )

            target_dir = _opencode_skills_dir()
            target_dir.mkdir(parents=True, exist_ok=True)

            # Clean-then-write: drop what the PREVIOUS manifest says we own,
            # so a dev install's private skills cannot survive into a public
            # one. Ownership is the manifest, never the nw- prefix, so a
            # user-created or foreign skill directory is left untouched.
            stale = remove_manifest_owned_assets(
                target_dir,
                _MANIFEST_FILENAME,
                None,
                manifest_key="installed_skills",
            )
            if stale:
                context.logger.info(
                    f"  \U0001f5d1\ufe0f Removed {len(stale)} previously installed "
                    "OpenCode skill(s) before rewrite"
                )

            installed_names = []
            installed_files = []
            support_files: dict[str, list[str]] = {}

            for skill in planned:
                entry = skill.entry
                resolved_name = skill.target_name

                skill_target_dir = target_dir / resolved_name
                if skill_target_dir.exists():
                    shutil.rmtree(skill_target_dir)
                if entry.source_path.is_dir():
                    # Whole folder: scripts and references travel with SKILL.md.
                    shutil.copytree(
                        entry.source_path,
                        skill_target_dir,
                        ignore=shutil.ignore_patterns(*SKILL_COPY_IGNORED),
                    )
                    source_file = entry.source_path / "SKILL.md"
                else:
                    skill_target_dir.mkdir(parents=True)
                    source_file = entry.source_path

                # Only SKILL.md is rewritten; support files keep their text.
                target_file = skill_target_dir / "SKILL.md"
                content = source_file.read_text(encoding="utf-8")
                content = _strip_forbidden_fields(content)
                if resolved_name != entry.name:
                    content = _rewrite_frontmatter_name(content, resolved_name)
                content = rewrite_host_paths(content, "opencode")
                target_file.write_text(content, encoding="utf-8")

                installed_names.append(resolved_name)
                installed_files.append(target_file)
                if entry.source_path.is_dir():
                    support_files[resolved_name] = [
                        relative.as_posix()
                        for relative in list_copy_files(entry.source_path)
                        if relative != Path("SKILL.md")
                    ]
                else:
                    support_files[resolved_name] = []

            _write_manifest(target_dir, installed_names, support_files)

            if skipped:
                for skip_msg in skipped:
                    context.logger.info(f"  \u26a0\ufe0f Skipped: {skip_msg}")

            context.logger.info(
                f"  \u2705 OpenCode skills installed ({len(installed_names)} skills)"
            )

            return PluginResult(
                success=True,
                plugin_name=self.name,
                message=(
                    f"OpenCode skills installed successfully "
                    f"({len(installed_names)} skills)"
                ),
                installed_files=installed_files,
            )
        except Exception as e:
            context.logger.error(f"  \u274c Failed to install OpenCode skills: {e}")
            return PluginResult(
                success=False,
                plugin_name=self.name,
                message=f"OpenCode skills installation failed: {e!s}",
                errors=[str(e)],
            )
        finally:
            shutil.rmtree(express_staging, ignore_errors=True)

    def uninstall(self, context: InstallContext) -> PluginResult:
        """Uninstall only nWave-installed OpenCode skills using manifest.

        Reads the manifest to determine which skills were installed by nWave,
        removes only those, and leaves user-created skills untouched.

        Args:
            context: InstallContext with shared installation utilities

        Returns:
            PluginResult indicating success or failure
        """
        try:
            context.logger.info("  \U0001f5d1\ufe0f Uninstalling OpenCode skills...")

            target_dir = _opencode_skills_dir()
            manifest = _read_manifest(target_dir)

            if manifest is None:
                context.logger.info(
                    "  \u23ed\ufe0f No OpenCode skills manifest found, skipping"
                )
                return PluginResult(
                    success=True,
                    plugin_name=self.name,
                    message="No OpenCode skills to uninstall (no manifest found)",
                )

            installed_skills = manifest.get("installed_skills", [])
            removed_count = 0

            for skill_name in installed_skills:
                skill_dir = target_dir / skill_name
                if skill_dir.exists():
                    shutil.rmtree(skill_dir)
                    removed_count += 1

            # Remove the manifest itself
            manifest_path = target_dir / _MANIFEST_FILENAME
            if manifest_path.exists():
                manifest_path.unlink()

            context.logger.info(
                f"  \U0001f5d1\ufe0f Removed {removed_count} OpenCode skills"
            )

            return PluginResult(
                success=True,
                plugin_name=self.name,
                message=f"OpenCode skills uninstalled ({removed_count} removed)",
            )
        except Exception as e:
            context.logger.error(f"  \u274c Failed to uninstall OpenCode skills: {e}")
            return PluginResult(
                success=False,
                plugin_name=self.name,
                message=f"OpenCode skills uninstallation failed: {e!s}",
                errors=[str(e)],
            )

    def verify(self, context: InstallContext) -> PluginResult:
        """Verify OpenCode skills were installed correctly.

        Checks that each skill listed in the manifest has a valid SKILL.md
        file with YAML frontmatter.

        Args:
            context: InstallContext with shared installation utilities

        Returns:
            PluginResult indicating verification success or failure
        """
        try:
            context.logger.info("  \U0001f50e Verifying OpenCode skills...")

            target_dir = _opencode_skills_dir()
            manifest = _read_manifest(target_dir)

            if manifest is None:
                # Check if source exists to distinguish "nothing to install"
                # from "install was skipped/failed"
                skills_source = _find_skills_source(context)
                if skills_source is None:
                    context.logger.info(
                        "  \u23ed\ufe0f No OpenCode skills to verify (none configured)"
                    )
                    return PluginResult(
                        success=True,
                        plugin_name=self.name,
                        message=("No OpenCode skills configured, verification skipped"),
                    )

                return PluginResult(
                    success=False,
                    plugin_name=self.name,
                    message=("OpenCode skills verification failed: manifest not found"),
                    errors=["Manifest file .nwave-manifest.json not found"],
                )

            installed_skills = manifest.get("installed_skills", [])
            missing_skills = []
            verified_count = 0

            for skill_name in installed_skills:
                skill_md = target_dir / skill_name / "SKILL.md"
                if not skill_md.exists():
                    missing_skills.append(f"{skill_name}/SKILL.md not found")
                else:
                    verified_count += 1

            # Support files come from the inventory recorded at install time, so the
            # check holds even when the source tree is gone.
            if "support_files" not in manifest:
                missing_skills.append(
                    "manifest has no support_files record: re-run the OpenCode "
                    "installer to record the installed support files"
                )
            inventory = manifest.get("support_files", {})
            for skill_name in installed_skills:
                missing_skills.extend(
                    _missing_support_files(target_dir, skill_name, inventory)
                )

            if missing_skills:
                context.logger.error(
                    f"  \u274c OpenCode skills verification failed: "
                    f"{len(missing_skills)} missing"
                )
                return PluginResult(
                    success=False,
                    plugin_name=self.name,
                    message=(
                        f"OpenCode skills verification failed: "
                        f"{len(missing_skills)} installed file(s) missing"
                    ),
                    errors=missing_skills,
                )

            context.logger.info(f"  \u2705 Verified {verified_count} OpenCode skills")

            return PluginResult(
                success=True,
                plugin_name=self.name,
                message=(
                    f"OpenCode skills verification passed ({verified_count} skills)"
                ),
            )
        except Exception as e:
            context.logger.error(f"  \u274c Failed to verify OpenCode skills: {e}")
            return PluginResult(
                success=False,
                plugin_name=self.name,
                message=f"OpenCode skills verification failed: {e!s}",
                errors=[str(e)],
            )
