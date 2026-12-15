"""Plugin for installing nWave role agents as Mistral Vibe subagents.

Vibe reads a user agent from ``<vibe home>/agents/<name>.toml`` (Vibe 3.1.5, ``AgentProfile.from_toml``). The file
stem is the agent name. The keys this plugin writes are the ones Vibe reads:

  display_name = "..."
  description = "..."
  agent_type = "subagent"
  instructions = "...role body, appended to Vibe's system prompt..."
  enabled_tools = ["read_file", "grep", ...]
  [tools.bash]
  permission = "ask"          (only for a scoped grant such as Bash(code-fact:*))

The main Vibe session starts a role through its agents tools. The declared Claude tools become Vibe's tool names
(the snake_case class names of Vibe's builtin tools). A scoped grant has no Vibe equivalent, so it becomes the tool
with ``permission = "ask"``, the narrowing Vibe lets an agent file set. Claude-only fields (model, maxTurns, skills)
have no Vibe key and are dropped; the role renderer inlines the frontmatter skills into the body first.

A manifest (.nwave-agents-manifest.json) records the installed names, so uninstall removes only nWave's agents.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from nwave_ai.platform.capability import provider_tool_name, split_declared_tools
from nwave_ai.platform.role_render import render_installed_role
from scripts.install.plugins.base import (
    InstallationPlugin,
    InstallContext,
    PluginResult,
)
from scripts.install.plugins.opencode_common import (
    ManifestPluginConfig,
    parse_frontmatter,
    remove_manifest_owned_assets,
    uninstall_with_manifest,
    verify_with_manifest,
)
from scripts.shared.agent_catalog import is_public_agent, load_public_agents
from scripts.shared.install_paths import vibe_agents_dir
from scripts.shared.skill_path_rewrite import rewrite_host_paths


if TYPE_CHECKING:
    from pathlib import Path


_MANIFEST_FILENAME = ".nwave-agents-manifest.json"

#: Claude tool name -> Vibe tool names. Vibe has no glob tool, so Glob maps to grep. Bash maps to every Vibe shell
#: tool, because Vibe offers git_bash or powershell in place of bash on Windows. SendMessage has no Vibe tool.
_VIBE_TOOLS: dict[str, tuple[str, ...]] = {
    "Read": ("read_file",),
    "Write": ("write_file",),
    "Edit": ("edit",),
    "Bash": ("bash", "git_bash", "powershell"),
    "Glob": ("grep",),
    "Grep": ("grep",),
    "Skill": ("skill",),
    "Task": ("task",),
    "WebFetch": ("web_fetch",),
    "WebSearch": ("web_search",),
}


def _find_agents_source(context: InstallContext) -> Path | None:
    """Locate the agents source directory from dist or project layout."""
    dist_agents = context.framework_source / "agents"
    if dist_agents.exists():
        return dist_agents
    project_agents = context.project_root / "nWave" / "agents"
    if project_agents.exists():
        return project_agents
    return None


def _declared_entries(tools_value: object) -> list[str]:
    """The declared tools as entries, from a CSV string or a YAML list."""
    if isinstance(tools_value, list):
        return [str(tool).strip() for tool in tools_value if str(tool).strip()]
    return list(split_declared_tools(str(tools_value)))


def vibe_tools(tools_value: object) -> tuple[list[str], list[str]]:
    """The Vibe enabled_tools for a declared tools field, and the tools that only a scoped grant gave.

    An unscoped grant on the same tool wins, as in the OpenCode projection.
    """
    enabled: dict[str, None] = {}
    scoped: dict[str, None] = {}
    unscoped: set[str] = set()
    for entry in _declared_entries(tools_value):
        names = _VIBE_TOOLS.get(provider_tool_name(entry), ())
        for name in names:
            enabled[name] = None
            if entry == provider_tool_name(entry):
                unscoped.add(name)
            else:
                scoped[name] = None
    return list(enabled), [name for name in scoped if name not in unscoped]


def _toml_string(value: str) -> str:
    """A TOML basic string: JSON string escapes are valid TOML basic-string escapes."""
    return json.dumps(value, ensure_ascii=False)


def transform_agent(content: str) -> str:
    """Render one Claude Code role (frontmatter + body) as a Vibe subagent TOML file."""
    frontmatter, body = parse_frontmatter(content)
    lines = []
    if frontmatter.get("name"):
        lines.append(f"display_name = {_toml_string(str(frontmatter['name']))}")
    lines.append(
        f"description = {_toml_string(str(frontmatter.get('description', '')))}"
    )
    lines.append('agent_type = "subagent"')
    scoped: list[str] = []
    if "tools" in frontmatter:
        enabled, scoped = vibe_tools(frontmatter["tools"])
        lines.append(
            "enabled_tools = [" + ", ".join(_toml_string(t) for t in enabled) + "]"
        )
    lines.append(
        f"instructions = {_toml_string(rewrite_host_paths(body, 'vibe').strip())}"
    )
    for name in scoped:
        lines.append("")
        lines.append(f"[tools.{name}]")
        lines.append('permission = "ask"')
    return "\n".join(lines) + "\n"


def _write_manifest(target_dir: Path, installed_agent_names: list[str]) -> None:
    manifest = {"installed_agents": sorted(installed_agent_names), "version": "1.0"}
    (target_dir / _MANIFEST_FILENAME).write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )


def _manifest_config(plugin_name: str) -> ManifestPluginConfig:
    return ManifestPluginConfig(
        plugin_name=plugin_name,
        target_dir=vibe_agents_dir(),
        manifest_filename=_MANIFEST_FILENAME,
        noun="agents",
        installed_key="installed_agents",
        host_name="Vibe",
        suffix=".toml",
    )


class VibeAgentsPlugin(InstallationPlugin):
    """Plugin for installing nWave role agents as Vibe subagents."""

    def __init__(self) -> None:
        super().__init__(name="vibe-agents", priority=38)

    def install(self, context: InstallContext) -> PluginResult:
        """Install public nw-* roles as <vibe home>/agents/<name>.toml."""
        try:
            agents_source = _find_agents_source(context)
            if agents_source is None:
                return PluginResult(
                    success=True,
                    plugin_name=self.name,
                    message="No agents to install (source directory not found)",
                )
            target_dir = vibe_agents_dir()
            if context.dry_run:
                message = f"Would install the public nWave role agents to {target_dir}"
                context.logger.info(f"  🚨 [DRY RUN] {message}")
                return PluginResult(
                    success=True, plugin_name=self.name, message=message
                )
            target_dir.mkdir(parents=True, exist_ok=True)
            # Clean-then-write: ownership comes from the previous manifest, never the prefix.
            remove_manifest_owned_assets(target_dir, _MANIFEST_FILENAME, ".toml")

            public_agents = (
                set()
                if context.dev_mode
                else load_public_agents(context.project_root / "nWave")
            )
            installed_names: list[str] = []
            installed_files: list[Path] = []
            for source_file in sorted(agents_source.glob("nw-*.md")):
                if not is_public_agent(source_file.name, public_agents):
                    continue
                content = render_installed_role(source_file, "~/.claude/skills")
                target_file = target_dir / f"{source_file.stem}.toml"
                target_file.write_text(transform_agent(content), encoding="utf-8")
                installed_names.append(source_file.stem)
                installed_files.append(target_file)
            _write_manifest(target_dir, installed_names)
            message = f"Vibe agents installed ({len(installed_names)} agents)"
            context.logger.info(f"  ✅ {message}")
            return PluginResult(
                success=True,
                plugin_name=self.name,
                message=message,
                installed_files=installed_files,
            )
        except Exception as error:
            context.logger.error(f"  ❌ Failed to install Vibe agents: {error}")
            return PluginResult(
                success=False,
                plugin_name=self.name,
                message=f"Vibe agents installation failed: {error!s}",
                errors=[str(error)],
            )

    def uninstall(self, context: InstallContext) -> PluginResult:
        """Uninstall only manifest-owned Vibe agents."""
        return uninstall_with_manifest(
            context=context, config=_manifest_config(self.name)
        )

    def verify(self, context: InstallContext) -> PluginResult:
        """Verify manifest-listed Vibe agents exist."""
        return verify_with_manifest(
            context=context,
            config=_manifest_config(self.name),
            source_finder=_find_agents_source,
        )
