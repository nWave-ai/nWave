# nWave Global Config Reference

**Location**: `~/.nwave/config.json`

This reference documents the configuration keys nWave actually reads from its
two canonical configuration files: the global file above and the per-project
file at `<repo>/.nwave/config.json`. Global values apply to every project
unless a project sets its own override.

## File locations and initialization

- **Global path**: `~/.nwave/config.json` (under `NWAVE_AGENTS_HOME` instead
  of your home directory, when that environment variable is set to an
  absolute path).
- **Project path**: `<repo>/.nwave/config.json`.
- **Created by**: A fresh install may leave both files absent. Configuration
  writes create the relevant tier: `mode`, `model set`, or `attribution` for
  machine settings; `project enable|disable|set` and `nwave-ai rigor` for project settings.
- **User-editable**: Yes, with a text editor.
- **Verification**: Run `nwave-ai doctor` to validate your config.

### Historical files (retired, migrated automatically)

Older installs used three separate files: `~/.nwave/global-config.json`,
`<repo>/.nwave/des-config.json`, and `<repo>/.nwave/local-config.json` (the
per-project activation marker, `{"enabled_for_repo": true|false}`). The
config writer merges the legacy files for the tier being written into its
canonical file, backs up the original bytes next to each retired file as
`<name>.unified-config.bak`, and deletes that retired file. A project-only
write does not migrate the global tier. Changing `mode` migrates the global
tier and changes only activation; documentation, attribution, model selection,
and other explicit preferences remain intact. Conflicting or malformed input
must be repaired before retrying. Read-only commands do not migrate files and
never use the retired paths as runtime fallbacks.

## Top-level structure (global file)

```json
{
  "activation": { "mode": "..." },
  "rigor": { "profile": "..." },
  "review": { "max_rounds": 2 },
  "documentation": { "density": "...", "expansion_prompt": "..." },
  "attribution": { "enabled": true, "trailer": "..." },
  "updates": { "check": false, "install": false, "controlled_launch": false, "notice": true },
  "model_runtime": { "default": { "provider": "...", "model": "..." }, "roles": {} }
}
```

`documentation` is optional. Fresh installs do not write it. `density` and
`expansion_prompt` are validated, shown by `nwave-ai status` and checked by
`nwave-ai doctor`; the current `nwdes` route has no wave-entry step that reads
them. `density` (`lean` or `full`) does not reshape a document's sections.
`expansion_prompt` describes optional explanation in chat after a completed
wave and does not open a CLI menu. They are separate controls.

`update_check` is retired. It does not control update checks and is removed
on the next explicit global or project config write; read-only commands do
not rewrite the file.

Per-project overrides live in `<repo>/.nwave/config.json` instead, with a
smaller set of public keys: `enabled` (activation marker),
`verbosity`, `attribution`, and `model_runtime` (set via `nwave-ai model set --project ...`, not via `project set`).
`audit_logging_enabled` and `audit_log_dir` are also project-tier keys (see
below), not global ones.

`nwave-ai rigor` also writes `review.max_rounds`, `documents.readable_brief` and `model_runtime.roles` to that file. See [`review`](#review-object-optional) below and the [rigor entry](cli.md#nwave-ai-rigor) in the CLI reference.

---

## Configuration keys

### `updates` (object, optional, global only)

`notice` is on unless it is `false`. `nwave-ai doctor` and the session-start hook print one line when the installed
release is older than the newest public release recorded in `.nwave/latest-release.json`. That file holds a
version string and a date, for example `{"version": "4.7.1", "checked": "2026-11-16"}`, and nothing else. Only
`nwave-ai update` and `nwave-ai update --check` write it, because they already contact the public package index;
the notice reads the file and sends no request. A record older than 30 days says nothing, and a record that is not
valid says nothing at session start while `nwave-ai doctor` reports it. If you never run `nwave-ai update`, no notice
ever appears. Turn it off with `"updates": { "notice": false }`.

`check` and `install` are independent boolean permissions, both off when
absent. Only explicit `true` grants a permission. The retired `update_check`
field grants neither permission.

```bash
nwave-ai update consent check on
nwave-ai update consent install on --confirm-old-sessions-closed
nwave-ai update consent controlled-launch on --confirm-controlled-launch
```

A check-only grant cannot install anything. Automatic installation requires
both permissions and the separate controlled-launch commitment. Revoke any
grant with its command and `off` (without a confirmation flag). Revoking
`check` prevents both automatic actions; revoking `install` or
`controlled-launch` leaves check-only behavior when checking is enabled.

Before granting install permission, close all older host sessions that started
before the activity registry was installed. The confirmation flag records your
statement; nWave cannot independently detect those older sessions. A false
confirmation can leave active work unprotected.

The controlled-launch confirmation means that future host sessions sharing
this package use `nwave-ai run HOST -- ARGS`. On POSIX, `HOST` can be
`claude-code`, `codex`, `opencode`, or `copilot`. For example:

```bash
nwave-ai run codex -- --no-daemon
nwave-ai run claude-code --
```

The wrapper records its session before starting the host. Both automatic
release checks and installation require controlled prelaunch and idle evidence
before the first release request. Ordinary native starts give guidance only:
native hooks cannot provide a reliable admission boundary. An explicit
`nwave-ai update --check` remains available outside controlled startup.

The selected registry lives under `<agents_home>/.nwave/activity/`. A shared
package lock and registry also live beside the owned virtual environment,
outside the directory that replacement removes. They coordinate sessions using
different configuration homes but the same package. Other sessions, unknown or
malformed records, or unfinished local work prevent both automatic actions.
Check-only startup needs check permission; installation also needs install
permission, the legacy-session confirmation, and the controlled-launch
commitment. The exclusive coordination covers discovery through completion.

Direct starts, disabled hooks, and detached work are outside the controlled
lifetime guarantee. Close that work before enabling automatic installation.
A surviving child process leaves its session record for explicit recovery;
the wrapper does not guess that work has ended.

Use `nwave-ai update sessions` to inspect the registry. Close a session in its
host first. If a record remains after that session has ended, remove it only
with `nwave-ai update sessions close KEY --confirm-closed`. Records are not
cleared from guessed process state or age.

An unsupported release channel, development installation, or missing install
provenance can refuse an update; permission is not a compatibility guarantee.
Read the reported stage and recovery action before retrying. No broad rollback
is implied.

Interrupted replacement leaves durable stage evidence in both the selected and
package registries. Even if the package version is now current, checks and
ordinary updates report `update-incomplete`, not success. After stopping all
remaining updater processes and affected sessions, use the reported environment
and project root:

```bash
nwave-ai update --recover --yes --confirm-stopped
```

Recovery proves the pinned package version, repeats the selected-host preflight
and synchronization, then applies the registered artifact migration. It clears
the evidence only after all stages succeed. If the pinned package is missing or
wrong, follow the reported package-owner restoration command first. Do not
delete the marker to bypass recovery.

`nwave-ai update --check` remains an explicit check that changes no installation. Like `nwave-ai update`, it
records the newest public release it saw in `.nwave/latest-release.json` (see the notice below).
`nwave-ai update --yes --root PATH` remains an explicit installation request;
it is not a command to grant persistent automatic-update consent. It takes the
replacement lock but does not establish global idle: close active work before
requesting a manual installation.

---

### `activation` (object, optional)

Controls the default activation mode for unmarked projects (repos without an
explicit per-project marker).

#### `activation.mode` (string, optional)

Valid values: `opt-in` (default) | `all`.

- **`opt-in`** (default): Unmarked projects are **inactive**. Hooks silently
  exit 0. Only projects whose `<repo>/.nwave/config.json` has `enabled: true`
  are active.
- **`all`**: Unmarked projects are **active** by default. Hooks fire in every
  repo unless that project's `<repo>/.nwave/config.json` has `enabled: false`.

**Default**: `opt-in`.

**How to set this**:

```bash
nwave-ai mode opt-in    # unmarked repos inactive (default)
nwave-ai mode all       # unmarked repos active
```

**Per-project override**: `nwave-ai project enable` / `nwave-ai project
disable` write the `enabled` field into the current repo's
`.nwave/config.json`; that value always wins over the global mode for that
repo.

**Example**:
```json
{
  "activation": {
    "mode": "opt-in"
  }
}
```

**For the complete mental model**, see [Activating nWave in a Project](../guides/activating-nwave-per-project.md).

---

### `rigor` (object)

#### `rigor.profile` (string)

Valid values: `lean`, `standard`, `thorough`, `exhaustive`, `custom`. When
set, it is the fallback source the documentation-density resolver uses for
`documentation.density` and `documentation.expansion_prompt` **whenever those
keys are absent** (see the cascade table below).

**There is no `nwave-ai` command that sets `rigor.profile`.** The global
fallback affects the wave-end explanation mode when an explicit
`documentation.expansion_prompt` is absent; a project copy is not an override.
The `nw-rigor` skill/command configures `model_runtime.default` or
`model_runtime.roles.<role>` via `nwave-ai model set` instead. It never derives
a model from a rigor level.

These are separate controls:

- `documentation.expansion_prompt` describes optional explanation in chat.
- `documentation.density` is a recorded reading preference (`lean` or `full`)
  that `nwdes` does not act on.
- `model_runtime` selects an explicit provider/model pair. Density and
  `rigor.profile` never select a provider or model.
- Required verification remains part of the selected delivery route. None of
  these preferences disables its tests, reviews, or examination obligations.

The names `lean` and `exhaustive` are labels, not measured guarantees of quality
or coverage. Selecting a profile, a density or a model does not establish that
verification passed.

**Example**:
```json
{
  "rigor": {
    "profile": "lean"
  }
}
```

---

### `review` (object, optional)

#### `review.max_rounds` (integer, optional)

The maximum number of review rounds per finding: a whole number from 1 to 5. Default: 2 (built-in).

Written by `nwave-ai rigor --review-rounds` to the project file. No command writes it to the global file, but the global file is read for it too.

Precedence: the project file, then the global file, then the built-in default. `nwave-ai rigor --show` prints the value with its source (`project`, `global` or `built-in default`), and `nwdes prompt` prints the same resolution in each role bundle. A value outside 1 to 5, or one that is not a whole number, makes `nwdes prompt` refuse, naming `review.max_rounds`.

This key is unrelated to `rigor.profile` above. `rigor.profile` is a fallback for the density and wave-end explanation settings, and no `nwave-ai` command sets it. `review.max_rounds` only sets the review limit.

**Example**:
```json
{
  "review": { "max_rounds": 3 }
}
```

#### `review.basis` (string, optional)

Valid values: `required`, `optional`. Nothing declared means `required`; `optional` is the explicit opt-out. Read by the single-lane route only.

With `required`, the verdict command of the single-lane route, run with `--outcome rejected`, is refused without `--basis`, and the refusal names the closed list. The list is `regression` (a case the base passes and the candidate fails), `acceptance-sentence` (a case that breaks a sentence of the request's acceptance), `new-loss` (the candidate loses or corrupts data the base kept) and `verification-invalid` (a defect that makes the required verification untrustworthy). A rejection gives one or more of these words with its red case. The words are stored on the verdict record; with `optional` a rejection without a basis is recorded as before.

Precedence: the project file, then the global file. A word outside the two values, or a file that cannot be read, makes the command refuse with WHAT, WHY and HOW.

**Example**:
```json
{
  "review": { "basis": "required" }
}
```

#### `review.class_decision` (string, optional)

Valid values: `required`, `optional`. Nothing declared means `required`; `optional` is the explicit opt-out. Read by the single-lane route only.

With `required`, once the rejected rounds of a delivery reach `review.max_rounds`, the packet command of the single-lane route for a NEW candidate is refused without `--class-decision TEXT` (at least 30 characters): the class of the finding that keeps returning and what makes the next instance impossible by construction, or the decision to split the goal. The decision is printed on the packet for the reviewer. A configuration file that cannot be read does not add a refusal: the command prints a warning on stderr and no decision is required.

Precedence: the project file, then the global file.

**Example**:
```json
{
  "review": { "max_rounds": 2, "class_decision": "required" }
}
```

---

### `request` (object, optional)

#### `request.domains` (string, optional)

Valid values: `required`, `optional`. Nothing declared means `required`; `optional` is the explicit opt-out. Read by the single-lane route only.

With `required`, the request command of the single-lane route refuses an acceptance sentence that holds an open quantifier (`every`, `all`, `each`, `any`, `never`, `always`, `none`, `whole`) unless the sentence names its domain as `[domain: ...]`. Only the acceptance section is judged, under the request's own sentence numbers.

Precedence: the project file, then the global file.

**Example**:
```json
{
  "request": { "domains": "required" }
}
```

---

### `documentation` (object)

#### `documentation.density` (string, optional)

Valid values: `lean`, `full`. Fresh installs do not set it. The current delivery
route has no wave-entry step and no completion step that reads it: `nwdes`
renders no HTML view and prints no documentation preference. The authoritative
documents and handoff are the Markdown that `nwdes document` renders from the
handoff. `nwave-ai status` and `nwave-ai doctor` still validate and report the
value.

**Cascade** (first match wins):
1. Explicit `documentation.density` in config.
2. `rigor.profile` mapping (see table below), if `rigor.profile` is set.
3. Hard default: `lean`.

A value outside `lean`/`full` is shown by `nwave-ai status` as
`Documentation density: invalid (...)`, and `nwave-ai doctor` fails its
documentation check for it.

**Example**:
```json
{
  "documentation": {
    "density": "lean"
  }
}
```

#### `documentation.expansion_prompt` (string, optional)

Valid values: `ask`, `always-skip`, `always-expand`, `smart`,
`ask-intelligent`. The current delivery route has no wave-entry step that reads
this preference: `nwdes` reads no documentation preference and renders no
completion offer. The value is still validated at install, shown by
`nwave-ai status` and checked by `nwave-ai doctor`. An assistant that applies
it does so by its own instruction, never through a CLI menu.

| Value | Assistant response after a completed wave |
|---|---|
| `ask` | Offers optional detail. |
| `always-skip` | Does not offer detail. |
| `always-expand` | Explains pertinent detail directly, without asking. |
| `smart` | Offers detail only if the result contains a concrete optional alternative, trade-off, risk, constraint, or deferred consequence. |
| `ask-intelligent` | Uses the same condition as `smart` and names at most two specific relevant topics from the completed result. |

The offer is a chat response, not a document edit. Accepting or ignoring it
does not change accepted documents or execute another delivery step. You may ask
for more detail directly at any time, even with `always-skip`.

`nwave-ai install` checks an explicit active `documentation.expansion_prompt`
before writing installation files. An invalid value stops the install with
accepted values in the error; correct the global value and retry. Installation
does not ask for or write a density preference.


**Cascade** (independent of the density cascade above): explicit value wins;
else the `rigor.profile` mapping; else hard default `ask-intelligent`.

**Example**:
```json
{
  "documentation": {
    "expansion_prompt": "ask"
  }
}
```

---

### `attribution` (object, optional)

Sets the machine attribution preference; project configuration can override
it, and credit is added only for active repositories with a supported commit
hook. Managed by `nwave-ai attribution <on|off|status>`; `status` reports the
effective preference and its source. See that command's own `--help` for the
shape written (`{"enabled": bool, "trailer": "..."}`).

---

### `audit_logging_enabled` / `audit_log_dir` (project-tier keys)

These are written to a **project's** `.nwave/config.json` (defaults
`audit_logging_enabled: true`, `audit_log_dir: ".nwave/des/logs"` on first
write), not to the global file. `audit_log_dir` is resolved with this
priority: explicit caller argument > `DES_AUDIT_LOG_DIR` environment
variable > `audit_log_dir` in the project's `.nwave/config.json` >
`<project root>/.nwave/des/logs` > `~/.claude/des/logs`. The project root is the
nearest ancestor of the working directory that holds a `.nwave` directory or a
`.git` entry (a file in a worktree), then `CLAUDE_PROJECT_DIR` when it is an
absolute path; with neither, the working directory. A session that moves into a
subfolder keeps writing to the same log. Home and system directories never mark
a project root.

---

### `tests` (object, optional)

What the project declares to `nwave-ai tests run` and `nwave-ai tests select`:
the classes, the ceiling and the wait limit of the account's test queue, the test commands run by
name, how to read the candidate's identity, how to check where the tool under
test resolves, and the rules of the test selection with the depth of each use.
The project's block replaces the global block whole. Every key and its default
is in the [Test Queue and Test Selector Reference](test-queue-and-selector.md).

---

## Rigor profile cascade table

Density/prompt inherited when `rigor.profile` is set and
`documentation.density` / `documentation.expansion_prompt` are absent:

| Profile | Inherited density | Inherited expansion_prompt |
|---------|---|---|
| `lean` | `lean` | `always-skip` |
| `standard` | `lean` | `ask-intelligent` |
| `thorough` | `full` | `always-expand` |
| `exhaustive` | `full` | `always-expand` |
| `custom` | `lean` | `ask-intelligent` |

If neither `documentation.density`/`expansion_prompt` nor `rigor.profile` is
set, the hard default is `lean` + `ask-intelligent`.

---

## `backups.max_count` (install-time key)

```json
{
  "backups": {
    "max_count": 3
  }
}
```

Read by the installer's backup pruning (`scripts/install/install_utils.py`)
from `~/.nwave/config.json`. Caps how many `nwave-*` backup directories the
installer retains; `0` disables retention. Unset uses the installer's
built-in default cap of `10`.

---

## Verifying your config

```bash
nwave-ai doctor
```

`nwave-ai status` is read-only and reports two separate lines: the resolved
documentation density with its provenance and the wave-end explanation
preference with its source. Density is resolved without
`expansion_prompt`, so an invalid explanation value does not hide the density
line.

`doctor` reports the resolved density and its provenance. It fails its
documentation check for an invalid density, explanation
preference, or rigor value and names the configuration file to repair.
It does not render documents. An invalid `documentation.expansion_prompt`
refuses `nwave-ai install`. An unknown
`rigor.profile`, a non-object `documentation`/`rigor` section, or an unreadable
or malformed config file is reported, never guessed into a preference.

The doctor's legacy reader treats an unreadable or malformed whole file as
absent. Its density result alone does not establish that such a file is valid.

---

## Troubleshooting

**Q: My config file doesn't exist. What's the default?**

No file is needed to read defaults. New repositories are inactive under
`opt-in`; attribution defaults to on and verbosity to standard when no tier
declares a value. The density resolver defaults to `lean`; wave-end explanations default to `ask-intelligent`
after completed waves.
Installation does not ask for density or create a file just to store it.
A command that writes configuration creates its relevant file.

**Q: Can I edit the config manually?**

Yes. Run `nwave-ai status` afterward to see effective values and their
sources. `nwave-ai doctor` checks installation health and active documentation
choices. An unreadable or malformed documentation configuration is reported,
never guessed into a usable preference.

**Q: Can I override density per project or per feature?**

Per-project overrides are limited to the closed set `nwave-ai project set`
accepts (`enabled`, `verbosity`, `attribution`); there is no per-project or
per-feature `documentation.density` override today.
