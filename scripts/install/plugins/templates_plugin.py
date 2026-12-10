"""
Wrapper plugin for templates installation.

Encapsulates the _install_templates() method from NWaveInstaller,
maintaining backward compatibility while enabling plugin-based orchestration.

Upgrade hygiene is manifest-driven (shared ``.nwave-manifest.json``
mechanism): install records the shipped asset names under the templates
family key; upgrade sweeps only manifest-tracked names absent from the
current source. Anything the record does not positively identify — user
templates included — is preserved (hard contract); a pre-record target is
adopted with a warning instead of swept.
"""

import hashlib
import shutil
from pathlib import Path

from scripts.install.install_utils import PathUtils
from scripts.install.plugins.base import (
    InstallationPlugin,
    InstallContext,
    PluginResult,
)
from scripts.install.plugins.template_drift import (
    TemplateDrift,
    compare_template_listings,
)
from scripts.shared.skill_distribution import (
    TEMPLATES_FAMILY_KEY,
    FamilyRecord,
    preserve_warning_message,
    read_family_record,
    sweep_retired_assets,
    unaccounted_names,
    write_family_record,
)


_REINSTALL = "uv run python -m nwave_ai.cli install --platform claude-code"


class TemplatesPlugin(InstallationPlugin):
    """Plugin for installing templates into the nWave framework."""

    def __init__(self):
        """Initialize templates plugin with name and priority."""
        super().__init__(name="templates", priority=30)

    def install(self, context: InstallContext) -> PluginResult:
        """Install templates into the framework.

        Args:
            context: InstallContext with shared installation utilities

        Returns:
            PluginResult indicating success or failure of installation
        """
        try:
            context.logger.info("  📦 Installing templates...")

            templates_source = self._source_dir(context)

            if not templates_source.exists():
                return PluginResult(
                    success=False,
                    plugin_name=self.name,
                    message="Templates source directory does not exist",
                    errors=[f"Source not found: {templates_source}"],
                )

            # Target directory
            templates_target = context.claude_dir / "templates"
            templates_target.mkdir(parents=True, exist_ok=True)

            source_names = frozenset(item.name for item in templates_source.iterdir())
            record = read_family_record(
                templates_target, key=TEMPLATES_FAMILY_KEY, adopt_legacy=True
            )

            installed_files: list[str] = []
            if not context.dry_run:
                self._reconcile_target(templates_target, record, source_names, context)
                installed_files = self._copy_templates(
                    templates_source, templates_target
                )
                write_family_record(
                    templates_target,
                    sorted(source_names),
                    key=TEMPLATES_FAMILY_KEY,
                    superseded_keys=record.superseded_keys,
                )

            copied_count = PathUtils.count_files(templates_target, "*.yaml")
            context.logger.info(f"  ✅ Templates installed ({copied_count} files)")

            return PluginResult(
                success=True,
                plugin_name=self.name,
                message=f"Templates installed successfully ({copied_count} files)",
                installed_files=installed_files,
            )
        except Exception as e:
            context.logger.error(f"  ❌ Failed to install templates: {e}")
            return PluginResult(
                success=False,
                plugin_name=self.name,
                message=f"Templates installation failed: {e!s}",
                errors=[str(e)],
            )

    def _reconcile_target(
        self,
        templates_target: Path,
        record: FamilyRecord,
        source_names: frozenset[str],
        context: InstallContext,
    ) -> None:
        """Sweep manifest-tracked retired assets; adopt a pre-record target."""
        if record.tracked is None:
            self._warn_unrecorded_templates(
                templates_target, record.accounted, source_names, context
            )
            return
        removed, blocked = sweep_retired_assets(
            templates_target, record.tracked - source_names
        )
        for name in removed:
            context.logger.info(f"  🗑️ Removed retired template: {name}")
        for name in blocked:
            context.logger.warning(
                f"  ⚠️ Cannot remove read-only retired template: {name}"
            )

    @staticmethod
    def _warn_unrecorded_templates(
        templates_target: Path,
        accounted: frozenset[str],
        source_names: frozenset[str],
        context: InstallContext,
    ) -> None:
        """Preserve-by-default: warn about items no record accounts for."""
        unrecorded = unaccounted_names(
            templates_target, accounted=accounted, expected=source_names
        )
        if not unrecorded:
            return
        context.logger.warning(
            preserve_warning_message(
                templates_target,
                unrecorded,
                family_label="templates record",
                item_label="item",
            )
        )

    @staticmethod
    def _copy_templates(templates_source: Path, templates_target: Path) -> list[str]:
        """Copy template files, preserving directory structure."""
        installed_files: list[str] = []
        for item in templates_source.iterdir():
            target = templates_target / item.name
            if item.is_dir():
                if target.exists():
                    shutil.rmtree(target)
                shutil.copytree(item, target)
                installed_files.extend(str(file) for file in target.rglob("*.yaml"))
                installed_files.extend(str(file) for file in target.rglob("*.md"))
            else:
                shutil.copy2(item, target)
                installed_files.append(str(target))
        return installed_files

    @staticmethod
    def _source_dir(context: InstallContext) -> Path:
        """The templates source: context.templates_dir, else framework_source/templates."""
        if context.templates_dir.exists():
            return context.templates_dir
        return context.framework_source / "templates"

    @staticmethod
    def _listing(root: Path) -> dict[str, str]:
        """Adapter read: relative POSIX path to SHA-256 digest of every file under root."""
        return {
            item.relative_to(root).as_posix(): hashlib.sha256(
                item.read_bytes()
            ).hexdigest()
            for item in sorted(root.rglob("*"))
            if item.is_file()
        }

    @staticmethod
    def _refusal(drift: TemplateDrift, source: Path, target: Path) -> str:
        """WHAT, WHY and HOW for one source file the installed copy lacks or differs in."""
        if drift.reason == "missing":
            what = f"WHAT: {drift.path} is missing from {target}."
            why = (
                f"WHY: the source tree {source} ships it, "
                "so the installed templates are incomplete."
            )
        else:
            what = f"WHAT: {drift.path} in {target} differs from {source}."
            why = (
                "WHY: the source and the installed copy hold different bytes, "
                "so the installed file is stale or was edited."
            )
        return f"{what} {why} HOW: reinstall the templates: {_REINSTALL}"

    def verify(self, context: InstallContext) -> PluginResult:
        """Prove the installed templates are the source tree, byte for byte.

        Every source file, in every folder and of any extension, must exist in the
        installed copy with identical bytes. Files the source does not ship belong to
        the user and are kept.

        Args:
            context: InstallContext with shared installation utilities

        Returns:
            PluginResult indicating verification success or failure
        """
        try:
            context.logger.info("  🔎 Verifying templates...")

            templates_source = self._source_dir(context)
            target_templates_dir = context.claude_dir / "templates"

            target_exists = target_templates_dir.exists()

            if not templates_source.exists():
                return PluginResult(
                    success=False,
                    plugin_name=self.name,
                    message="Templates verification failed: source directory does not exist",
                    errors=[
                        f"WHAT: the templates source {templates_source} does not exist. "
                        "WHY: the installed copy cannot be proven against a source that is absent. "
                        f"HOW: restore the nWave source tree, then run: {_REINSTALL}"
                    ],
                )

            source_listing = self._listing(templates_source)
            if not source_listing:
                return PluginResult(
                    success=False,
                    plugin_name=self.name,
                    message="Templates verification failed: source tree holds no files",
                    errors=[
                        f"WHAT: {templates_source} holds no template files. "
                        "WHY: nothing can be proven installed from an empty source. "
                        f"HOW: restore the templates in the source tree, then run: {_REINSTALL}"
                    ],
                )

            installed_listing = (
                self._listing(target_templates_dir) if target_exists else {}
            )
            drift = compare_template_listings(source_listing, installed_listing)
            if drift:
                summary = (
                    "target directory does not exist"
                    if not target_exists
                    else f"{len(drift)} of {len(source_listing)} source files "
                    "missing or different"
                )
                return PluginResult(
                    success=False,
                    plugin_name=self.name,
                    message=f"Templates verification failed: {summary}",
                    errors=[
                        self._refusal(item, templates_source, target_templates_dir)
                        for item in drift
                    ],
                )

            context.logger.info(f"  ✅ Verified {len(source_listing)} template files")

            return PluginResult(
                success=True,
                plugin_name=self.name,
                message=f"Templates verification passed ({len(source_listing)} files)",
            )
        except Exception as e:
            context.logger.error(f"  ❌ Failed to verify templates: {e}")
            return PluginResult(
                success=False,
                plugin_name=self.name,
                message=f"Templates verification failed: {e!s}",
                errors=[str(e)],
            )
