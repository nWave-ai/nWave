# nwexpress

A small stdlib-only step recorder for the express mode. An executor records each step of a delivery through it;
the tool refuses missing or wrong values, runs the commands it is given, and renders briefs from what was recorded.
No model, no network. Python 3.11+. The file facilities are chosen per host (nwcore.domain.platform). On POSIX every verb runs as
before. On native Windows the file writes go through folder handles (nwcore.adapters.windows_nt); that path is exercised on a
simulated platform only, and its real-system tests are pending a run on a Windows system. CHANGES.md states the rest.

nwexpress is shipped with nWave as the `nwexpress` console command (see `[project.scripts]` in `pyproject.toml`);
`scripts/release/public_allowlist.yaml` publishes `src/nwexpress/`. The guide for users is `docs/guides/nwexpress/README.md`.

## Shipped schemas and template

- `schemas/`: one schema file, the shipped current schema. `init` without `--schema` uses it; `templates/versions.toml` declares it by `current_schema`.
- `examine` runs after `handoff`: an examiner other than the executor records one verdict line per fixed row. It is a verdict step: a replay never records it again from its kept submission, so it stays stale until an examiner records it for the new candidate.
- `handoff` is a prereview step: recording it runs the checks the project declares (see below).
- Sizes (S, M, L) and pauses for the person: see the sizes section below. `templates/express.v11a.tmpl` through `express.v11e.tmpl` are its prompt templates; `--template` chooses one.
- `templates/express.v1.tmpl`: the prompt template. `prompt` uses it unless `--template` names another shipped one.
- `templates/versions.toml`: the manifest of the prompt templates and of the current schema. It names the templates in use for each shipped schema version, the default, the retired template names and `current_schema`. `prompt` refuses a retired name as retired and any other unknown name as unknown; the unknown-name refusal lists exactly the templates in use.
- Any other schema or template is refused. A workspace whose `schema.toml` holds a retired schema is refused by every
  command that reads it, and `init` refuses a retired source; the refusal gives WHAT, WHY and HOW. The retired
  versions are listed in `CHANGES.md`.

## How to run it

Run from the root of the repository that hosts the work (git on the PATH; Python 3.11+):

    export PYTHONPATH=src
    python -m nwexpress init --mode auto --feature <run-name>
    python -m nwexpress prompt --feature <run-name> --repo-root <clone> --request <request.md> --mode auto
    python -m nwexpress next --feature <run-name>
    python -m nwexpress status --feature <run-name>

- `init` records the base commit `--base REV` (default `HEAD`) and its repository in `baseline.json`; it copies no tree into the workspace. It copies the skills folder into the workspace kit (`kit/skills`) and
  records a fingerprint per part in `kit.json`. `--skills DIR` copies skills from DIR instead.
- `--mode` is `auto` or `interactive`. `prompt` requires it. The workspace keeps the first mode; a later prompt with the
  other mode is refused.
- Workspaces are scratch: keep them under `$HOME/.cache/nwave/`. Never create a
  workspace inside a repository checkout.
- `record STEP --feature FEATURE --repo-root ROOT` takes scalar fields as `--NAME VALUE` and list or path fields as repeated
  `--item NAME=VALUE`. Command fields run in `--repo-root` without a shell; a value with a shell operator is refused.
- `next` prints the step that is ready and its fields, with the skills to read before it. `status` shows each step's
  revision and state. `document --kind summary|decisions|trace` renders Markdown from the journal, writes it to `nwexpress/<kind>.md` below the feature folder of the lane (the folder nwdes names through its destinations: `nwdes.feature.directory`, or the feature tier's `nwdes.directory`; the feature is the lane's branch `lane/<feature>`), and prints it. A checkout that is not a lane writes nothing and says `NOT WRITTEN` on stderr. A refusal writes nothing. `export` prints the
  journal as one JSON array. `sentences --request FILE` numbers the sentences of a request (`--file` is the same option, kept for earlier callers); `sentences --feature FEATURE --repo-root ROOT` numbers the REQUEST.md that `request` wrote for that run, and with `--request` it binds the run so its refusals print runnable commands.
- `request --feature FEATURE --card ID --title TEXT --problem FILE --acceptance FILE [--scratch DIR] [--deliver FILE] [--decisions FILE] [--force]` writes `REQUEST.md` in the workspace from the one standing-block template, `templates/request.md`, and the sections given (a file, or `-` for stdin, for one section at most). It refuses, with WHAT, WHY and HOW and writes nothing, when the card, title, problem or acceptance is missing, when a card id is not in board form, or when a section file is unreadable, or when `--scratch` is blank or spans several lines; it refuses to replace an existing request unless `--force` is given. It checks that the parts are present and readable, not that they are right. The scratch folder is optional: without `--scratch` the request declares the workspace's `.scratch` folder; an explicit value is declared as given, wherever it lies. The request states the declared folder on one line, and the review packet prints that same folder for the reviewer; the reviewer's folder dies with the workspace only when it is the workspace's `.scratch`, and a folder the owner gave is kept by its owner. The executor writes scratch only in `<lane>/.scratch`, which git ignores (the root `.gitignore`) and reclaim treats as rebuildable, so it is removed with the delivery. The RED values of the oracle step are kept in the workspace `journal.jsonl`.
- `request` runs the same lane rule as `prompt` and `record`: from a checkout other than the lane of a live run it refuses before any write, names the lane, and prints a line that runs from the lane (`--repo-root` set to the lane). REQUEST.md is written into the run's decision folder in the lane, whatever the working directory.
- `request.domains` in `.nwave/config.json` is `"required"` or `"optional"` (nothing declared means required). Unless it is `"optional"`, `request` refuses an acceptance sentence that says every, all, each, any, never, always, none or whole as a whole word and has no `[domain: ...]` in the same sentence; the refusal names each sentence with the number the request gives it. The standing block of the template is not judged.
- `kit status` compares the installed skills folder with the checkout's `nWave/skills` folder: exit 0 when every file
  matches, 1 when one differs or is missing or extra, 2 when a file cannot be read.
- `lane open --repo-root CHECKOUT --feature F --base REV` makes the delivery as a git linked worktree at `<lanes.root>/F` of the repository (`lanes.root` defaults to `lanes`, the placement nwdes lane open uses): a new branch `lane/F` at the base commit that shares the repository's objects, hook directory and config, so no full copy is made. The commit-msg and pre-commit hooks a `.pre-commit-config.yaml` declares are installed once for every worktree, and the trunk guard is installed (below). Each refusal is decided before anything is written, with WHAT, WHY and HOW: a source that is not a git checkout, a base that names no commit, a forbidden or nearly full target, a reference-transaction hook that is not nwexpress's, and a missing pre_commit, which also removes the worktree it had made. `prompt` and `init` install the two hooks in a work tree that declares them. A delivery root is a linked worktree, or a clone made by the earlier clone route; the primary checkout is refused.

Feedback rule: run observations go to Lyra with `observe`, task prefixed with
DYNAMIC-FEEDBACK.

## Use it in five commands

    export PYTHONPATH=src
    python -m nwexpress init --feature <feature> [--base REV]
    python -m nwexpress next --feature <feature>
    python -m nwexpress record discuss --feature <feature> --value "..." --item "promises=P1: ..."
    python -m nwexpress status --feature <feature>
    python -m nwexpress document --kind summary --feature <feature>

The pre-feature baseline: `init` records the base commit (`--base REV`, default `HEAD`, the commit before the change)
and the repository it belongs to in `baseline.json`; it keeps no copy of the tree. A RED or probe run reads that tree
from git: the commit is checked out, detached, into a folder of its own, as a shared clone of the repository (so git commands run in the folder see HEAD and the history, and the source repository is not changed). A commit with no files is checked out the same way. No git hook configured for the account or the system runs while the checkout is made (`core.hooksPath` is set to the null device for both git commands). The folder is removed when the step is recorded, and when the run is interrupted. A refused run keeps it so the refusal can be inspected; the next run of the step replaces it. Run `init` from the repository root or from a delivery worktree, with git on the PATH.
Without git the warning says so, and every probe case is recorded as `could-not-verify` instead of differing from the
pre-feature tree. A workspace created before this change still holds its old copy under `baseline/`; new runs do not
read it, and it can be removed by hand.

`--feature` and `--repo-root` name the run of every command: its run record is the nwexpress folder of the private folder of the lane (git's answer for `--git-path nwdes`, ADR-CORE-003 Amendment 3), and its clone is the lane `<repo-root>/<lanes.root>/<feature>` when that lane exists, else the repository. The run record ends with its lane: after `lane reclaim` removes the lane, replay and the other run verbs refuse with what, why and how. The tool reads no environment variable for it. Scalar fields are `--NAME VALUE`;
list and path fields are repeated `--item NAME=VALUE`; command fields run in
`--repo-root` (default: cwd) without a shell. A command field holds one invocation: an operator that a shell would act on
(`&&`, `||`, `;`, `|`, a redirection, a newline, or a `$` or backtick outside single quotes) is refused before anything
runs, and the HOW line repeats the words before the first chain operator. Record each further check as its own revision.
Quoted operators are data: `sh -c 'a && b'` is one invocation.

Every command field runs through the account's test queue of `nwave-ai tests run`
(`nwave_ai.testrun`, in the repository that ships this copy), in the first class the
project of `--repo-root` declares: the executors' commands and the repository hooks wait in
one line. A command has 300 s from the moment it starts; the wait for a place is counted
neither in that limit nor in the recorded duration. The queue lives under the nWave home
(`NWAVE_AGENTS_HOME`, else the account's home): one queue per account, so two accounts on
one machine do not coordinate. When the queue cannot be loaded the command is not run:
the field is refused with the reason. A command that waits past the wait limit the project
declares is not run either: the field is refused with the runs ahead of it named.
The pre-review checks a project declares (see the prereview section below) run through the same queue,
in the last class the project declares, each with 3600 s from the moment it starts.

A successful `record` prints its usual `next:` line, then one block that names the step
`next` would give and the command that asks for it. A `replay` that replays stale steps
prints the block after its replayed lines; a `replay` with nothing stale prints the block
after its `nothing is stale` line. When every step is recorded, the block names `handoff`
and the command that confirms it. When steps remain but none is ready, it names each
waiting step and the command that asks again. `next`, `status` and refusals print no block.

## Delivery worktrees, the trunk guard, storage and reclaim

- Trunk guard: `lane open` installs a reference-transaction hook in the hook directory that the repository shares with all its worktrees. It refuses an update of the trunk (`lanes.trunk` of the repository configuration, then of the global one, default `master`) made from a worktree other than the main checkout. It guards against ACCIDENTS only: a wrong `git branch -f`, `update-ref` or push from a delivery. It is NOT a wall: `git -c core.hooksPath=... update-ref ...` goes through, and the real recovery is the reflog of the trunk and the single-writer rule. A hook of the same name that nwexpress did not write is never overwritten; `lane open` is refused instead.
- Storage: before `lane open` and `init` create a folder, the file system of its target, read from `/proc/self/mountinfo`, must not be forbidden, and its volume must have at least 10 GiB free. The forbidden types default to `tmpfs` and `ramfs`, and the forbidden sources to `/dev/zram`. The keys are the common storage keys, in the `storage` section of `.nwave/config.json` of the repository, else of `~/.nwave/config.json`: `storage.min_free_gib`, `storage.forbidden_filesystems`, `storage.forbidden_sources`. A key the repository sets replaces the global one. No environment variable sets the threshold. The old spelling `nwexpress.storage.*` is refused with the new key named. Where no mount table can be read, the warning says that the type could not be verified; nothing passes silently.
- Reclaim: `lane reclaim --feature FEATURE --trunk BRANCH` removes one finished delivery: its worktree, its branch and its workspace folder. It reports every blocker in one pass, each with WHAT, WHY and HOW, and removes nothing while one stands: uncommitted or untracked files in the worktree that no rebuildable rule admits; a commit of the branch that the trunk does not hold by patch equivalence (`git cherry`, so a cherry-picked commit counts as integrated); a merge commit the trunk does not hold; an ignored path that no rebuildable rule admits. Three sources make a path rebuildable, and any one admits it: `lanes.disposable` of the effective configuration (the repository's `.nwave/config.json`, else the global one, read by nwdes's own reader and matched by nwdes's glob rule); the built-in data file `src/nwcore/adapters/lane/rebuildable_caches.txt` (a folder name, matched as a directory part at any depth, or a root-relative path prefix, matched whole parts, never by pattern); nothing else. `nwdes lane integrate` applies only `lanes.disposable` for now. A file that only carries a folder's name is work. Without a readable configuration reclaim judges with the built-in rules alone and prints a `note:` line saying so. A detached HEAD is refused, and its HOW names the full sha to archive as a tag first. The branch is deleted only at the tip it proved integrated. The repository's object store is not touched. Reclaim takes one workspace; it does not scan the runs root.
- The data file names `.scratch`, the lane scratch folder that the request declares. A folder of that name is rebuildable and goes with its delivery; a file named `.scratch` is work and blocks the removal.
- Test runs: run them with `nwave-ai tests run`, the one account test queue, which is the only door for a test run. The request template states this rule to the executor. The queue admits a run by its class and free space, and a command that nwexpress starts from a queued run runs under that run's ticket and takes none of its own.
- Trunk guard, refusals before any write: `lane open` is refused, with WHAT, WHY and HOW, when `core.hooksPath` is set globally or locally, because the guard would be written into a hooks directory the tool does not own. A refused `lane open` leaves no worktree, no branch and no guard. The one residue of a failing pre-commit install is the project's own hook files, which the refusal names.
- Reclaim, two more refusals: a delivery whose branch is the trunk (the `--trunk` argument or `lanes.trunk`, default `master`) is refused as a protected trunk branch; a branch checked out in another worktree is refused, because `git update-ref -d` would bypass git's own protection. Both keep the branch and the trunk.
- Storage, overlay file systems: an overlay mount is judged by the file system of its upper directory, where its writes land. The lower directory is read-only and is not judged. An overlay whose upper directory no mount holds is reported as unverified, never allowed silently.
- Formal model: none, by decision. The trunk guard is one ref check, reclaim is a sequence of explicit preconditions over facts read from git, and concurrent ref updates are serialised by git's ref locks, so no property here needs a state-space search; the claims are the tests named in the oracle record.

## Slices of a request

A request may list its slices under `## Slices` or under `Slices:`, one numbered line each (1 to n, in order; indented lines continue the slice before). `nwexpress work set --feature F --repo-root R --size M --why '<sentence>' --request FILE` declares the size and the slices together; `nwexpress slice plan --feature F --repo-root R --request FILE` records the plan alone. A request with one slice, or none, records nothing and the delivery runs as before; a size S request with more than one slice is refused.
- `prompt` of an M or L request that names no slices prints, before the executor block, the line `propose slices: this change is M; name the thin slices in the request` and how to add them. The tool never splits a request by itself.

- `status` prints the current slice first, `slice k of n: <title> (not in review | in review | accepted)`, then every other declared slice in request order: `(accepted)` for an earlier one, `(not started)` for a later one. The state is read from the recorded verdict for the candidate checked out now: `accepted` needs an accepted verdict that names that candidate and answers that still derive it; `in review` needs a packet of the current slice; `not in review` otherwise.
- `nwexpress slice next --feature F --repo-root R` starts the next slice once the current slice is accepted. It records the accepted candidate in `slices.json` and prints `slice k+1 of n`. It refuses with WHAT, WHY and HOW, writing nothing, for a slice with no accepted verdict for the candidate checked out now, for an unreadable candidate, and for the last slice.
- `packet --kind review` of slice k > 1 prints `difference since slice k-1 accepted at <candidate>` with the changed paths and the `git diff` to run; it refuses a candidate that is the one slice k-1 was accepted at.
- `prompt --request FILE` of slice k > 1 prints slice k's sentence and the accepted candidate, not the whole request. Slice one and a one-slice delivery print the request as before.
- Steps are not scoped per slice: the records of slice one stay in the journal, and a later slice re-records a step as a new revision. A step recorded over a new candidate makes the handoff stale and the tool replays it, which needs a verdict for that candidate; record the reviewer's close before the steps of the next slice.
- The examination is not a step a slice waits for: `slice next` checks no step.
- Tests: `tests/test_slice_next_and_review.py` (the CLI promises of slice two, seen red first on the base commit), `tests/test_slice_plan_laws.py` (the plan's advance law, generated), `tests/test_slice_plan_and_status.py` and `tests/test_slice_architecture.py`. They do not show that a reviewer judges a difference rightly, nor how slices should be cut.

## Refusals

A refusal exits 2, writes nothing, and prints three lines. The one exception is a refused RED, probe or comparison run: its pre-feature tree (`red-tree` or `baseline-tree`, under the workspace) stays in place so the refusal can be inspected, and the next run of the same step replaces it (see the pre-feature baseline above).

    WHAT: field 'promises' needs at least 1 item(s), got 0
    WHY: Each promise as 'P1: sentence', numbered so the oracle can map to it.
    HOW: python -m nwexpress record oracle --feature FEATURE --item 'promises=<item>' ...

Values the tool cannot know appear as `<placeholders>` in HOW. A HOW line that names a command is meant to be run as
written. Exit 1 is an unexpected failure, printed with WHAT, WHY and HOW too.

Configuration files: `.nwave/config.json` of the repository and the global `~/.nwave/config.json` are read strictly by every command that reads them. A duplicate JSON key, or a directory at either path, is a refusal before anything is written: exit 2, with the file named in WHAT and the cause in the same line. A file that is absent is no configuration; a file that is not one JSON object is refused.

## A small fix: schema express-fix

Start a delivery with `init --schema express-fix` when the change is a bounded fix: a defect, a stale test, one rule.
It has two steps at every size: `fix` (each promise in one sentence, the tests that state it, the mapping of promises to
tests, and the red run on the pre-feature tree, which the tool runs itself) and `craft` (the green run and the scorecard).
There is no oracle matrix, design, selfreview, handoff, examine or brief step. The reviewer answers six closed rows, FIX-1
to FIX-6: the behaviour holds through its public entry, every new test was seen failing on the base and passing on the
candidate, the diff holds only the declared change, no wrong input is accepted in silence, dependencies point inward and
each assertion would fail on a plausible wrong value. The executor's chain ends at the packet; a round limit is an owner
decision written in the merge message. For a refactor that keeps behaviour, use `express-refactor`; for a change with a
design or several slices, use the default schema.

## How a reviewer answers: the printed commands

`packet` prints, below the rows, a "How to answer" list: for each row the filled `review answer set` command of a yes and
of a no, and one not-judged line. Copy the row's line and replace only the `<...>` placeholders. The options a line shows
are the ones the shared check (`src/nwcore/review/check_answer.py`) requires for that row's proof: a no carries
`--expected` and `--observed`, a case row also `--red`; an absence or reading row refuses `--red`; a not-judged carries
`--reason`. The one place that derives them is `src/nwcore/review/answer_commands.py`; nwdes reads the same module for the
command it prints after a refused or missing answer. A refused answer prints the row's own filled command as its HOW.

## A refactoring delivery: schema express-refactor

Start a delivery with `init --schema express-refactor` when the change moves code without changing its behaviour:
the tests that exist must pass before and after it, and a public interface or port that changes is declared with the
tests it migrates. Do not use it for new behaviour or a bug fix: start those with the default schema (`init` without `--schema`).
Its five steps are the same at every size (S, M, L); no oracle, design, algebra, model, probe or examine step is due.

- `equivalence` records the base commit, which must be the commit the workspace started from, the existing tests that touch the change and the golden corpus chosen as the
  oracle, and the JUnit report of the chosen tests run on the base commit: every chosen test must be in that report
  and every occurrence of it must have passed there, or the record is refused. Its deviation table is one row per change of a public
  interface or port, `D1 | what changes | migrated=TEST`, or the single item `none`; any other item is refused. No
  failing test is needed first and no new behaviour test is written. When the trunk moved and removed a chosen test, the
  deviation table names it in a row that names the trunk commit; deriving that row automatically is planned in card t-0849 and is not built yet.
- `arrival` names an existing document that describes the arrival, a path the base commit holds (an ADR row, for
  example); with it no design is due. A path that is only in the working tree is refused. With no document it records
  the short design of the slice. When the document row describes code the base no longer has, the difference is recorded
  in the design line, the slice is narrowed to the code that exists on the base, and each module of the row that has
  nothing to move is named; the executor decides this and does not wait for the owner.
- `craft` records the green command's JUnit report, which must hold every chosen test of `equivalence` passed, the
  migrated tests, which the deviation table names (the table is their one record; craft asks no second list), the scorecard, and optionally
  `architecture_tests`: the architecture test files the change uses. Each guards general-law rows: dependencies point inward, no effect or tool word inside the core, an external system reached only through an adapter, no cycles. They are run in the slice when the change reaches a guarded boundary,
  and they are not new behaviour tests. Each named file must exist inside the project root, and the green report must
  name it: a testcase whose classname is the file's module path (dots for slashes, without `.py`), or a class inside that
  module (`module.Class`). A name that leads outside the root, with `..`, as an absolute path or through a link, is refused
  before any file is read; a missing file and an existing file the report omits are refused with their own reasons.
  A chosen test the trunk moved is taken out of the required set only when the lane has composed the moved trunk (a commit
  the trunk added after the base is in the lane's history), the equivalence record declares the test's file in the optional
  field `chosen_test_files` (one `TEST_ID = PATH` per test: a file that exists at the base commit, whose module is the test's
  CLASSNAME (a class-based id such as `module.Class::name` is accepted), and whose text at the base commit mentions the test's
  NAME; a file that does not mention the name is refused, because a test lives in the file that defines it), and that exact
  path changed on the trunk after the base and the slice did not touch it. A changed
  file counts only when its path equals the declared path: no stem and no suffix is guessed. A chosen test with no declared
  file is never taken out, so a record that omits the field refuses the removed test and names the field as the way to
  declare it. The slice's own changes are read from the merge base with the trunk, so the trunk's own changes never count as
  the slice's; conflict resolutions are the lane's changes and count. A lane that never composed the
  trunk behaves as on the base. Such a test is never written by hand as a deviation row. craft names it with the trunk
  commit that changed its file, the words "changed on the trunk, not by this slice", and the tests that commit left in the
  same folder as suggestions, or "none: no equivalent on the trunk". The suggestions are not verified, and the record reads
  `incomplete` for each taken-out test. The surviving chosen tests run once through the green command on the trunk tip,
  exported into the workspace folder `trunk-tip` and removed when the run ends; a survivor that fails there refuses craft,
  and the record names the run. The author names the replacement of a taken-out test in the same field:
  `TEST_ID = PATH => REPLACEMENT_ID`, where REPLACEMENT_ID is a test the lane's head holds (one file at the head has its
  module and mentions its name; no file, or more than one, is refused at record time). craft clears the taken-out test only
  when its named replacement passed in the candidate's green run and in the trunk-tip run (the tip run runs the named
  replacements too). A replacement that did not pass on either tree, or was not run there, keeps its test unverified: craft
  records it with the reason, and the handoff refuses with WHAT, WHY and HOW naming the test and the replacement. A
  suggestion from the folder never clears a test, and a taken-out test with no named replacement is refused as before. A
  chosen test in a file the slice and the trunk both changed is still refused, and the refusal names the file. A recorded
  base that names no commit (such as `--output=PATH`) is refused before git reads it.
- `selfreview` records the author's answers to the seventeen dimensions (`answers`). The executor then stops at READY FOR
  REVIEW, with the candidate frozen by packet. The independent review is run by the reviewer and recorded by its verdict (`review close`); selfreview asks for no copy of that summary.
- `handoff` records the summary and what was not verified; its prereview checks run when it is recorded.

The tool reads the base report the executor wrote; it does not run the base tests itself. The base checks judge the
base commit that `init` recorded. The schema's version is `refactor-v1` (its first line), listed in `templates/versions.toml`.
The default schema is `express.toml`, the file `init` without `--schema` copies.

The review of a refactoring delivery asks its own list of seven rows, REF-1 to REF-7, at every size: the refactor subject
of the question catalog (`src/nwcore/review/questions.toml`). `packet` prints those seven rows and no row of another
subject; `review answer set` refuses any id outside them; `review close` derives ACCEPTED only when all seven are yes and
REJECTED when one is no. The subject follows the schema version named in the first line of the delivery's schema, not the
work size. Every other schema is reviewed by the four packet lists, as before.

REF-1, REF-3 and REF-5 ask about production code, so they apply only to a change that holds a production file: a path with no
folder named `tests` or `docs` among its folders, at any depth. The change is the working tree against the base, uncommitted
and untracked files included, as the candidate identity covers them. For a change that holds none, `packet` prints those three
rows with the sentence `not applicable: no production file in the change`, `review answer set` refuses them, and they are not
asked, so they neither block nor are needed for the verdict. One production file in the change asks them again. When the
change cannot be read, every row is asked.

### Where the nWave choices of the refactor and fix rows live (tool layer)

The printed rows of the refactor and fix lists ask about a property any software project can answer, and point to the rules that project declares. They state no choice of nWave's own development. The catalog holds no producer field for a review-only row, so the choice a row used to state is recorded here, in the tool layer, and is never printed.

| Row | Choice the earlier wording stated | Where it lives now |
|---|---|---|
| REF-1 | equivalence; base commit and candidate | the tests judged before and after the change; the equivalence set is nWave's term |
| REF-2 | deviation table; a guard as a new check file (law file) | the change record of migrated tests; the rule for adding checks is nWave's doctrine (`nw-test-design-mandates` section 9, CLAUDE.md) |
| REF-3 | verb; characterization corpora; stdout, stderr, exit code | the verbs of this tool; the committed goldens (5 Dec 2026 ruling: green on base and candidate, goldens unedited); the observed outputs and status |
| REF-4 | promises, acceptance sentences, expectation charter rows | the Request promises; the scenario sentences; the expectation charter rows |
| REF-5 | hexagonal core and adapters; no tool word in the core; planted violation; general laws | nWave's architecture rules (CLAUDE.md) and the architecture tests (`tests/nwcore/architecture`) |
| REF-6 | ADR row | the ADR-CORE-004 row the Request names; the change log is `CHANGES.md` |
| REF-7 | deviation table; port change | the migration deviation table; a change to a driving or driven port |
| FIX-1 | Request; public entry; command line | the delivery Request; the nwexpress CLI or the driving port the design declares |
| FIX-2 | base commit, candidate, JUnit report | the lane base; the commit under review; the JUnit file of each run |
| FIX-3 | diff | the change itself |
| FIX-4 | exit code | the exit status of a verb of this tool |
| FIX-5 | dependency direction; where effects live; file layout | nWave's architecture and layout rules (CLAUDE.md, architecture tests) |
| FIX-6 | public entry | the public interface of nwexpress |

## What each step records

- `oracle`: the request sentences mapped to promises (`sentence_map`; the standing sections of the request template are not request sentences), scenarios, conflict lines with decisions, the
  promise and scenario mapping to tests, the interfaces and edge matrix, the laws (generated tests), the messages, and
  the RED run. The RED command runs on the pre-feature tree with this change's test files copied over it, except that a declared test file which exists on the base commit and holds every mapped test name runs from the base when the change touches no code path other than the declared test files and this delivery's generated decision folder (the nwexpress child of its feature folder, which holds the tool's own decision files; nothing else under docs is exempt). That is owner amendment, 5 Dec 2026: a fix that only repairs a stale test is judged by the base version of that test. Any other change copies every declared file over, so a passing mapped test is refused. The working tree is read when the RED runs: a production change written after the RED is recorded is not seen by it. The failing
  test ids are recorded, and a mapped test that passes there is refused. The RED report stays on the pre-feature tree; a
  copy is kept under the workspace (`output/red.report.xml`), and when the results path holds no file the tool places that
  copy there, through no link and never over an existing file. The results path is judged after the run and refused when
  its file is missing, empty or blank, not a readable JUnit report, or holds no failing mapped test. The refusal's how line
  removes the file with `rm --` and records the oracle again, so the tool places the kept report.
- `design`: owners of each rule, reuse decision, paradigm, boundaries, domain types, invariants with witnesses, and
  whether refactor commits must come before the feature commits (`prefactoring`).
- `model`: `modeled` with a model file, a check command, invariant witnesses and a mutant the checker must reject, or
  `not_needed` with a reason. `quint run` is a bounded random simulation, not a proof; `quint verify` is a bounded symbolic check by Apalache, needs apalache-mc on the PATH, and a pass means no violation within its stated bound. Neither proves the property for all depths.
- `craft`: the feature commits, the green test command, the scorecard command and the Jev outcome (`typesafe`).
- `refactor`: after green, refactor commits made after the feature commits, each checked on its parent and on itself.
- `probe`: cases that run against the build and are compared with the pre-feature outcome.
- `selfreview`: one answer per row the size asks, from the question catalog (`ID: yes - evidence` or `ID: no - reason`). A row whose proof is a reading takes a yes with a PATH:LINE of an added line; a no refuses the record, so fix it now and record the step again; a replay over another candidate refuses the answers given for the earlier one.
- `handoff`: the summary; each guarantee-style sentence is checked against the change. With `prereview = true` it
  also runs the checks of `.nwave/prereview.json`.
- `examine`: an examiner's id and one verdict line per fixed row.

## Review: answers, the frozen candidate and verdicts

- `packet --kind review --feature FEATURE --repo-root ROOT` prints the review packet and freezes the candidate: `commit:<hash>` when nothing is
  uncommitted, else `tree:<digest>` with a warning. It refuses to freeze, and writes nothing, when a commit of the lane names `feat`, `fix`, `perf` or `refactor` and changes only documents (files under `docs/` or Markdown); the refusal names each such commit and the type to use (`docs`), and its HOW line rewrites those messages in one rebase. The trunk is the branch that `lanes.trunk` names, read from the main checkout's configuration, then from the global one; it must be a branch (`refs/heads/<name>`) other than the branch the lane is on. When the trunk is known, the lane's own commits are the commits from the recorded base to HEAD that the trunk does not hold, so trunk commits that a rebase brought in are never named. When the trunk is unknown (no `lanes.trunk`, a name that is not a branch such as `HEAD`, a tag or a misspelling, the lane's own branch, or a configuration file that cannot be read), the packet judges every commit from the base, as it did before, and prints `trunk unknown: judging every commit from the base (<reason>)` on stdout before any refusal it raises; the refusal's own WHAT, WHY and HOW are unchanged. Without a recorded base it warns that the commit types were not checked.
- The packet prints `size: <P> production lines, <T> test lines, <F> files` for a candidate that is a commit: the changed lines (added plus deleted) of the files outside `tests/` and `docs/` give P, those of the files under `tests/` give T, and F counts the changed files from the recorded base to the candidate. The lines of `docs/` files count in no line total. A candidate that is not a commit prints `size: not measured: <reason>`.
- `review answer set --feature FEATURE --repo-root ROOT --subject IDENTITY --question ID --answer yes|no|not-judged --locator LOCATOR`
  records the answer to one question the packet prints. A `no` carries `--expected` and `--observed`, and for a case question
  `--red COMMAND`, a command run without a shell that must fail on the candidate; a `not-judged` carries `--reason`. Every
  defect of the answer is refused in one pass, and a refused answer writes nothing.
- `review close --feature FEATURE --repo-root ROOT --reviewer ID --candidate IDENTITY` records no verdict chosen by the reviewer. The
  verdict is derived from the answers to the packet's questions (ADR-CORE-004 A4 and A27), in this order: (1) a question with
  no answer, or a binding question answered `not-judged`, is **incomplete**: no verdict is recorded and no round is counted;
  (2) a binding question answered `no` is **rejected**; (3) an open danger-floor finding (`review finding add`) is **rejected**
  and its id is printed after the blocking questions; (4) otherwise the verdict is **accepted**. An advisory question answered
  `no` is a note on an accepted verdict, and an advisory question answered `not-judged` blocks nothing. The close prints each
  blocking `no` row, each floor finding, each note, and the round line. A verdict is recorded only for the identity frozen last,
  while the candidate still has it. At the review round limit (`review.max_rounds`) a rejected verdict says so.
- A review carries over a change of form. When the candidate on disk is a later commit than the
  accepted one and the change from the accepted commit to it is **prose only**, the gate (handoff, examine) holds, `review.jsonl` gets one
  `carried` line naming the accepted identity, the observed identity and each changed file with the kind of its proof, and no packet, verdict
  or round is written. The tool decides from the two trees, file by file, and a file it cannot read, parse or classify makes the whole change
  not prose only, so the old path (a new packet and a new review) applies. Prose is: a brief (`docs/feature/**/brief.md` or `summary.md`); a
  `.py` file whose syntax tree is identical once docstrings are removed, unless a comment carries a directive (noqa, `type:`, pragma, nosec,
  `fmt:`, pylint, ruff, mypy, a shebang, an encoding cookie) that was added, removed, changed or moved, or a docstring changed in a file that
  reads docstrings at run time (`__doc__`, getdoc, click, typer, docopt, pydoc, cmd) or holds a doctest (`>>>`); a `.md`, `.markdown` or `.txt`
  file, added or changed, under a root the project declares in `prose.roots` of `.nwave/config.json` (a list of folders ending in a
  slash, or path patterns with `*` and `**`; nothing declared means no document is prose). Everything else is not prose: any other extension, a
  deleted or added file, a rename, a mode change, a symbolic link, a binary, a file over 1 MiB, an accepted commit that is not an ancestor of
  the candidate, and a candidate that is a digest of an uncommitted tree. A refusal for such a change says, in its WHY line, each file and why it
  defeated the proof, and its HOW line says a new round is needed. The independent review of behaviour is unchanged.
- `packet --kind review --class-decision TEXT` states the decision on the class of the finding that keeps returning, or to split the goal. Unless `review.class_decision` is `"optional"` in the configuration, a packet for a new candidate is refused when the rejected rounds have reached `review.max_rounds` and no decision (30 characters or more) is given; the packet then prints `class decision: ...` for the reviewer.
- `replay --feature FEATURE --repo-root ROOT` records the stale steps again from their kept submissions. A step that relies on a
  re-recorded step is stale until it is recorded again.

The general free-form finding is retired: the verbs `review record` and `review withdraw`, and the flag `--outcome`, are removed,
and no verb withdraws a recorded finding. A review that rejects a candidate is recorded by its answers. The one finding form that
remains is the danger-floor finding (`review finding add`, above), which blocks an accepted verdict while open. The next candidate
is reviewed by a new packet.


## Prereview checks

When `handoff` is recorded in a schema with `prereview = true`, the tool reads `.nwave/prereview.json` at the root and runs what it declares:

    {"checks": [{"name": "NAME", "command": ["PROGRAM", "ARGUMENT"]}], "remote": {"command": ["PROGRAM"]}}

## Sizes, pauses and the refactor currency

The shipped schema adds sizes, pauses for the person and the refactor currency to the steps above.

- A step may name the sizes it is due in (`sizes = ["S", "M", "L"]`) and the sizes after which the person is asked (`pauses`). A field may require a size: the seventeen self-review answers `answers` of `selfreview` have `required_sizes = ["M", "L"]`, so size S records the self-review step without them, and sizes M and L also record the answers. The independent review is not a field of `selfreview` in `express`: it is recorded by `review answer set` and derived by `review close` (see the review section above). A `handoff` at size S or M, and an `examine` at size L, is refused until an accepted derived verdict holds for the candidate on disk.
- `nwexpress work set --size S|M|L --why TEXT [--owner-note TEXT --author ID]` declares the size, kept in `size.json`; a lowering needs the owner's note and id. `nwexpress answer --author ID --text TEXT` records the reply to the pause awaited, kept in `answers.json`; both files are written atomically. A workspace created while the key `state.strategy` is `journal` (in the repository `.nwave/config.json` or the global file, `document` by default) keeps the size declarations in `size.jsonl` instead, and `strategy` in the workspace names it; the default writes no `strategy` file.
- A record refuses a step the size does not make due, a step while a pause awaits an answer, a closing step while a due step is unrecorded (naming the missing steps), and a sized workspace with no size declared.
- The interactive prompt text depends on the schema: a schema with pauses asks the person only at its pauses; a schema without pauses keeps the earlier text that stops for the person at each step, so those runs do not change.
- A probe case is run on the pre-feature tree with the change's test files copied over it (`application/red_tree.py`, shared with the RED run). Exit 4 there is a usage error and shows as could-not-verify.
- A refactor stays current across commits that change only documents; `status` re-reads git and states the reason when a code commit came after the named refactor commits.
- Tests: `tests/test_size_gate.py`, `test_interactive_pause.py`, `test_probe_overlay.py`, `test_refactor_recheck.py`, `test_size_laws.py`; the formal model is `models/size_gate.qnt` with its mutants in `models/size_gate_mutant*.qnt`.

## Prereview file: optional members and refusals
Both members are optional. Each check runs once, in declared order, without a shell, and is stopped after 3600 seconds.
A check that exits non-zero, cannot start or is stopped refuses the record; nothing is written. A passing run keeps a
receipt in the record. No file means the receipt says `no checks declared`, which is not a pass. A file that cannot be
read or does not have this shape refuses the record. `remote`, when declared, is requested once per clean candidate and
its exit code is recorded without refusing the record.

## Jev

`prompt --jev authorized|unauthorized` sets the Jev consent of the run; without the flag the repository
`.nwave/config.json` decides, then the global `~/.nwave/config.json` (`jev` key), then `authorized`. The prompt
appends a `## JEV CONSENT` section. Jev never gates a step: the optional `typesafe` field on `craft` records one of
`requested: REFERENCE`, `unavailable: REASON`, `refused: REASON` or `no open choice`, and `document` shows it.

## Tests

    cd tests/nwexpress
    python -m pytest -q -p no:cacheprovider

The tests drive the CLI as a subprocess. `tests/test_retired_schemas.py` covers the refusal of a retired schema and
the shipped schema set. The retired schema files kept under `tests/fixtures/retired/` are fixtures, four in all. Two of them
are read by tests, so the refusal of a retired schema is proven on their real bytes; the other two are kept with no test that
runs their bytes.

## Layout

- `src/nwexpress/domain/`: pure rules (schema, step, field, journal, refusal, retired schema digests, review and candidate).
- `src/nwexpress/application/`: recorder, briefs, prompt, initialiser, review and replay.
- `src/nwexpress/infrastructure/`: the CLI, the TOML schema reader, the JSON-lines journal, the command runner and the git readers.
- `schemas/`, `templates/`, `models/` (the review protocol model), `tests/`.

`SPEC.md` states the schema format, the commands and the exit codes. `CHANGES.md` lists the retired versions.
