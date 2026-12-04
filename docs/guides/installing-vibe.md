# Installing nWave for Mistral Vibe

## Goal

After this guide, Mistral Vibe has nWave's public skills, its role agents, and
the nWave guard. Every skill is also a Vibe slash command, so you start a wave
with `/nw-deliver` or ask `/nw-buddy` what to do. The guard checks Vibe's shell,
write and edit calls before they run, and it refuses a call when it can't check
it.

**What Vibe gets:** public skills in `~/.vibe/skills/`, public role agents as
Vibe subagents in `~/.vibe/agents/`, and a guard plugin in
`~/.vibe/plugins/nwave/`. The installed Python package supplies `nwave-ai` and
`nwdes`.

## Prerequisites

- **Python 3.11 or later**, and **uv** or **pipx**, as in the
  [Installation guide](installation-guide/).
- **Mistral Vibe 3.1 or later.** Check with `vibe --version`.

## Install

```bash
uv tool install nwave-ai
nwave-ai install --platform vibe --dry-run
nwave-ai install --platform vibe
```

If `VIBE_HOME` is set, the installer writes under that folder instead of
`~/.vibe/`. It writes:

| Path | Purpose |
|------|---------|
| `~/.vibe/skills/nw-*/` | nWave skill folders, each one also a slash command |
| `~/.vibe/skills/.nwave-manifest.json` | Ownership manifest for those skills |
| `~/.vibe/agents/nw-*.toml` | Public role agents, as Vibe subagents |
| `~/.vibe/agents/.nwave-agents-manifest.json` | Ownership manifest for those agents |
| `~/.vibe/plugins/nwave/plugin.json` | The guard plugin's manifest |
| `~/.vibe/plugins/nwave/ai.mistral.vibe/hooks.toml` | The guard's `pre_tool` hook |
| `~/.vibe/plugins/nwave/.nwave-des-manifest.json` | sha256 of the hooks file nWave wrote |

The installer never edits your own `~/.vibe/hooks.toml` or `config.toml`.

## How the guard works

The guard is one `pre_tool` hook. It matches `file_system.bash`,
`file_system.write_file` and `file_system.edit`, and it runs
`python -m nwave_ai.hooks PreToolUse --host vibe`. That adapter sends a shell
call to the kept guard as `Bash` and a file call as `Write` or `Edit`. A refusal
goes back to Vibe as `{"decision": "deny"}` with the guard's reason, and the
model sees that reason. A commit-attribution rewrite goes back as a changed
`tool_input`.

The hook is `strict`. If Python is missing, the hook times out, or the module
fails, Vibe denies the call. So a broken runtime blocks your shell and file
calls until you repair it, and the deny reason tells you to rerun the installer.
That's the price of a guard that fails closed.

## Role agents

Each public role becomes a Vibe subagent, such as `nw-software-crafter`. The
main session starts a role through Vibe's agents tools. The installer maps the
role's declared tools to Vibe tool names. For example, `Read` becomes
`read_file` and `Bash` becomes `bash`. A scoped grant such as
`Bash(code-fact:*)` has no Vibe equivalent, so the role gets the tool with
`permission = "ask"`. Vibe has no field for a role's model or turn limit, so
those settings are dropped.

## Skill precedence

Vibe reads `~/.vibe/skills/` first, then `~/.agents/skills/`, which is where the
Codex install writes. If you also install Codex, both copies exist, and their
bodies differ only in host paths.

## Check installation

```bash
nwave-ai doctor
```

Expected: under "Native platforms detected", doctor reports `vibe-skills`,
`vibe-agents` and `vibe-guard-plugin` as verified. In Vibe, type `/nw-` and check that the nWave skills appear. Start a
new session after you install, because Vibe loads plugins and agents when a
session starts.

To check the guard, ask Vibe to run `git stash` in a scratch repository. The
guard should refuse it with the stash guard's reason.

## Upgrading

Rerun `nwave-ai install --platform vibe`. The installer replaces only the skill
folders and agent files that its manifests list. It replaces the guard plugin
only while its hooks file still matches the recorded digest.

## Uninstall

```bash
nwave-ai uninstall
```

The uninstaller removes the listed skills and agents, and the guard plugin
while its hooks file still matches its digest. It leaves every other skill,
agent and plugin in place.

## Limits

- There is no end-to-end install test for Vibe. Like Devin and Amp, it relies
  on the installer's own checks.
- The guard matches Vibe's qualified tool names. A later Vibe release that
  renames a tool would leave that tool unchecked until nWave updates the match.

## References

- [Vendor support](./vendor-support.md)
- [Installing for Codex](./installing-codex.md)
- Mistral Vibe: [Hooks](https://docs.mistral.ai/vibe/code/cli/hooks)
