# Upgrade a project that already runs nWave

> **Who this is for:** the root LLM of a project that runs an earlier nWave version, and the person who owns that project.
> **What you get:** the exact steps that bring the project to the new version, what each step changes, and how to check it.

You do not need to read the release notes first. Run the steps in order. Each step is safe to run twice. No step
moves or deletes a file of your project without telling you.

The steps below are for a project that runs nWave 4.10. If the project runs 3.x, read
[Migrate from 3.x](./migrating-from-3x.md) first.

## 1. Install the new package and check the three commands

Update the package with the tool that installed it (`pipx upgrade nwave-ai`, `uv tool upgrade nwave-ai` or
`pip install --upgrade nwave-ai`). Then run:

```bash
nwave-ai version
nwdes --help
nwexpress --help
```

`nwexpress` is new: 4.10 does not have it. If the shell says `nwexpress: command not found`, the old package is still the
active one, or the folder that holds the console scripts is not on `PATH`. For pipx, run `pipx ensurepath` and open a new shell.

Your own scripts and notes are outside nWave. Search them for the old lane folder of your hand-made flow (for example
`grep -rn "worktrees\|nexus-lanes" <your tools folder>`). nWave lanes live in `<project root>/lanes/<feature>`; a worktree
anywhere else is not an nWave lane.

## 2. Refresh the host files

The agents, skills and commands that your AI tool reads are copies. A new package does not change them until you install again:

```bash
nwave-ai install
nwave-ai doctor
```

`nwave-ai install` finds the hosts on the machine. Name one with `--platform claude-code`, `--platform opencode` and so on.
Close and restart the open sessions: a session that is already open keeps the old text.

## 3. Refresh the guidance of each project

Go to the root of each project that uses nWave and run `nwave-ai install` there. It rewrites only the block between the two
nWave markers in `CLAUDE.md` and `AGENTS.md`. The text you wrote stays. Check the result:

```bash
git diff CLAUDE.md AGENTS.md
```

If the project is not yet enabled, the command says so and gives the next command: `nwave-ai project enable --yes`.

## 4. Declare the trunk before the first lane

`nwdes lane open --feature <name>` opens `<project root>/lanes/<name>` on the branch `lane/<name>`. Two things matter:

- **The project must declare its trunk.** Put this in `.nwave/config.json`, keeping the other keys:
  `{"lanes": {"trunk": "main"}}`. Without it the command refuses and prints this same instruction.
- **You do not need to ignore `lanes/` yourself.** The command adds `lanes/` to `.git/info/exclude`, a local file that is
  not committed. If you want the rule in the repository, add `lanes/` to `.gitignore` yourself.

The command also refuses a volume that holds no lasting bytes (a RAM disk). Open the lane on a disk, or change
`storage.forbidden_filesystems` in `.nwave/config.json`.

Finish or archive your old hand-made worktrees with plain git. nWave does not know them and never removes them.

## 5. Check where your documents live

The new version reads one key, `documents.root`. Its default is `docs`. nWave 4.10 ignored this key.

| Your project | What to do |
|---|---|
| Documents are under `docs/` (product, feature, ADR folders) | Nothing. The folders are the same on both versions. |
| You set `documents.root` in `.nwave/config.json` for 4.10 | It had no effect on 4.10. Check that it names the folder where your documents really are. The new version reads it and refuses with `FeatureUnknown` when the handoff is not under that folder. |
| A team member still runs 4.10 on the same project | Do not set `documents.root` until everyone has upgraded: 4.10 writes to `docs/`. |

Role texts now give the documents to `nwdes document write` and `nwdes document read`. A role needs the new `nwdes`
to run them, so finish step 1 and step 2 before you start a delivery.

The protected folders (`documents.protected`, default `docs/guides`, `nWave/skills`, `nWave/templates`, `nWave/agents`)
cannot hold a document that nwdes writes. If your project keeps its own files there, no action is needed.

## 6. Check the whole project

```bash
nwave-ai status
nwdes --help
```

`nwave-ai status` shows the effective configuration of the project and the host files it found.

## What this guide does not do

- It does not move or rename your documents.
- It does not edit the scripts and notes you wrote.
- It does not convert 3.x roadmaps or logs.

## When something fails

Each refusal of `nwdes`, `nwexpress` and `nwave-ai` names what failed, why, and the command that fixes it. Run that command,
then run the step again. If the message does not help, open an issue with the message text and the output of
`nwave-ai version`: https://github.com/nWave-ai/nWave/issues
