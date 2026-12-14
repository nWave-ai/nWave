# nwexpress: current specification

## Schema (TOML)

A schema is a file with `[[step]]` tables and nothing else at the top level. Each step holds:

- `id`, `title`, `help` (text); `needs` (list of step ids that must have a record first);
- `repeat` (bool: may be recorded again, each record gets a revision); `replay` (bool: may be recorded again by `replay`);
- `verdict` (bool: a verdict step is never recorded again by `replay`); `prereview` (bool: the handoff runs the declared checks);
- `skills` (list of skill directory names to read before the step);
- `[[step.field]]` tables.

Each field holds `name`, `kind`, `help`, and by kind: `required`, `choices`, `min_items`, `max_items`, `min_chars`,
`expect` (`pass` or `fail`, command only), `covers`, `covers_sentences`, `cross_with`, `categories`, `needs_ids`,
`prefix_ids`, `ids`, `evidence_chars`, `decides`, `contract`, `locator_ids`, `verifies`, `after_craft`, `runs_on`,
`generated`, `predicted_by`, `decided_by`, `checked_claims`, `review`, `must_fail`, `names_tests`, `compare_baseline`,
`fallback`. An unknown key is refused. The field kinds are `text`, `list`, `enum`, `int`, `bool`, `paths`, `command`,
`cases`, `scenarios`, `conflicts` and `typesafe`.

Under `api = 1` a schema may also hold `[[check]]` and `[[judge]]` tables. A `[[judge]]` row holds `id`, `reason` and `remove_when`, each non-empty text. A `[[check]]` row holds `id`, `step`, `kind`, `order` and, for kind `judge` (the only kind so far), `judge`: the id of a `[[judge]]` row. Orders are integers, and no two checks of a schema share one. The judge of an id is the public function of that name in `nwexpress.application.judges`; the judge ids and the functions of that module must be the same set, or every command that reads the schema refuses it. A record runs the checks of its step in order; a judge reads the step's fields through `Facts.value`, and a finding refuses the record before anything is appended. An unknown key in either table is refused, even when its value is empty. A schema without `api = 1` keeps refusing both tables as unknown keys.

A schema whose name or bytes are one of the retired versions listed by digest in `src/nwexpress/domain/retired_schema.py` is refused, with WHAT, WHY and HOW.

## Workspace

A workspace directory holds `schema.toml` (a copy of the schema), `journal.jsonl` (append-only records), `mode`,
`kit.json` and `kit/skills` (the skills copied at init), `baseline.json` (the pre-feature base commit and its repository; no copy of its tree),
`review.jsonl` (packets, verdicts and answers; a verdict is derived from the answers to a packet's questions and is never chosen) and `.lock` (held for each write). The workspace is chosen by `--feature FEATURE`; no environment variable names it.

## Commands

- `init [--schema NAME|FILE] --feature FEATURE [--base REV] [--mode auto|interactive] [--skills DIR]`: creates the workspace. Without `--schema` it uses the shipped current schema, which `templates/versions.toml` declares as `current_schema`.
- `prompt --feature FEATURE --repo-root ROOT --request FILE --mode auto|interactive [--template NAME] [--authority TEXT] [--baseline TEXT] [--jev authorized|unauthorized]`: prints the executor prompt.
- `request --feature FEATURE --card ID --title TEXT --problem FILE|- --acceptance FILE|- [--scratch DIR] [--deliver FILE|-] [--decisions FILE|-] [--force]`: writes REQUEST.md from `templates/request.md` and the sections given; without `--scratch` it declares the workspace's `.scratch` folder; refuses with WHAT, WHY and HOW and writes nothing when a required part is missing or unreadable, and replaces an existing request only with `--force`.
- `next`, `status`, `document --kind summary|decisions|trace`, `export`, `sentences --request FILE` (`--file` is the same option; `sentences --feature FEATURE --repo-root ROOT` numbers the run's REQUEST.md).
- `record STEP --feature FEATURE --repo-root ROOT (--FIELD VALUE | --item FIELD=VALUE ...)`: records one revision of a step.
- `replay --feature FEATURE --repo-root ROOT`: records again every stale step, in schema order, from its kept submission.
- `packet`, `review answer set`, `review close`: the review commands in README.md.
- `packet --kind review --out FILE`: creates FILE, a NEW file inside the run's record folder (the workspace, which git keeps outside the candidate), and never replaces an existing file, whatever it holds, including a symbolic link, which is refused unfollowed; a refusal names a free name the same command accepts. The review log and the journal are refused by name. A folder outside the record folder is not probed. A failed writability probe or write names the errno's cause and its repair. A file system that refuses the hard link (EPERM, EOPNOTSUPP) is refused with the packet printed without `--out` as the repair. Stdout is the path and the candidate identity; freeze notes go to stderr. Without `--out` the packet prints as before.
- Stated limit of `--out` (not fixed, by decision): containment is checked on the pathname of the destination's parent, and the publish is a hard link made later, so a folder on that path swapped for a symbolic link between the check and the write would place the packet outside the record folder. No file is overwritten or deleted by this: the publish is a no-replace link, and the temporary file is created exclusively and removed only after this run created it. The attacker must be the same user, racing a window of milliseconds on a local developer tool. Closing it needs descriptor-relative links, which are POSIX-only, while the product also runs on Windows (the portability rule of the project); no incident has shown it, so the cost is not taken on (GDP-10).
- The review gate carries an accepted review over a later commit when the tool proves from the two trees that the change is prose only (briefs, Python comments and docstrings no tool reads, documents under the `prose.roots` the project declares); it writes one `carried` line and no round, and any file it cannot prove makes the change a new review round. The rules and their refusal are in README.md, `Review: answers, the frozen candidate and verdicts`.
- `lane open --repo-root CHECKOUT --feature F --base REV`: a delivery worktree at `<lanes.root>/F` of the repository on the branch `lane/F` at the base commit, with the commit hooks and the trunk guard; refused with WHAT, WHY and HOW when the target is forbidden or nearly full, or when `core.hooksPath` is set globally or locally (nothing is written in that case).
- `lane reclaim --feature FEATURE --trunk BRANCH`: removes one finished delivery (its worktree, branch and workspace folder) only when no uncommitted, untracked, unintegrated, merge or ignored content would be lost, the branch is neither the trunk (`--trunk` or `lanes.trunk`) nor checked out in another worktree; an ignored path is safe when `lanes.disposable` of the effective configuration or the data file admits it; reports every blocker. A detached HEAD is refused, with the sha to archive as a tag. A missing or unreadable `lanes.disposable` prints a `note:` line and judges with the data file alone.
- `slice plan --feature FEATURE --repo-root ROOT --request FILE`: records the slices the request lists under `## Slices` or under `Slices:` (numbered 1 to n in order, indented lines continue the slice before). Refused with MissingFact when the section is absent or no request is named, with PartInvalid when it is not numbered in order, with AlreadyExists when a different plan is held. A request with one slice writes nothing. `status` then prints the current slice first as `slice 1 of n: <title> (state)` and each other declared slice as `(accepted)` or `(not started)`.
- `work set --feature FEATURE --repo-root ROOT --size S|M|L --why SENTENCE [--request FILE]`: with `--request` also records the slices of that request as `slice plan` does. Size S refuses a request with more than one slice with PolicyRefused, and a size decrease without the owner's note is refused as before; both are decided before any write, so a refusal writes neither the size nor the plan.
- `prompt --request FILE` of an M or L request that names no slices prints, before the executor block, `propose slices: this change is M; name the thin slices in the request` and a `how:` line. It writes nothing and splits nothing.
- `slice next --feature FEATURE --repo-root ROOT`: starts the next slice once the slice in force has an accepted verdict for the candidate checked out now; prints `slice k of n accepted at <candidate>` and `slice k+1 of n: <title> (not in review)`. Refused with PolicyRefused (no accepted verdict for the current candidate, or the last slice), InputUnreadable (the candidate cannot be read) or MissingFact (no slice plan); nothing is written in a refusal.
- `prompt --request FILE` of slice k > 1 prints slice k's sentence and the accepted candidate; `packet --kind review` of slice k > 1 prints the difference since the previous accepted candidate and refuses the candidate already accepted.
- `kit status`: compares the installed skills folder with the checkout's skills folder.

## Refusals and exit codes

A refusal prints WHAT, WHY and HOW on three labelled lines and exits 2; it writes nothing except that a refused RED, probe or comparison run keeps its pre-feature tree (`red-tree` or `baseline-tree`) until the next run of the step replaces it. An unexpected failure exits 1
with the same three lines. A successful command exits 0. `kit status` exits 1 when a skill file differs and 2 when a
file cannot be read.

## Shipped files

- `schemas/`: the one shipped schema file, the shipped current schema; every `.toml` in the folder is shipped.
- `templates/express.v1.tmpl` (the default), and the v11 templates `templates/express.v11a.tmpl` to `express.v11e.tmpl`, chosen with `--template`.
- The templates in use, the default and the retired template names are listed in `templates/versions.toml`; a name it retires is refused as no longer distributed, and any other unknown name is refused as unknown.
- The source under `src/nwexpress/`, and the tests under `tests/`.
