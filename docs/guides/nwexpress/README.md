# Deliver one request with nwexpress

nwexpress runs one request from start to end and records each step. One executor agent delivers the change in its own lane, a git worktree. An independent reviewer judges the result. Choose it over working directly when you need a reviewer's verdict on record. Choose it over nwdes when you do not need separate product or design roles. Start with `nwexpress lane open`.

*Type mapping (DIVIO):* primary **how-to**. The guide shows how to run one request through nwexpress, from the lane to the merge. Sections marked **Explanation** say what the tool is and why its steps come in this order. Sections marked **Reference** are lookup tables. For the full text of a flag, run `nwexpress <command> --help`.

**Audience.** You and your assistant, who decide the scope and the trade-offs. One executor agent runs the commands in the lane.

## Explanation: what nwexpress is

nwexpress is a step recorder for one delivery.

- One **executor** agent delivers one request from start to end. It records each step with `nwexpress record`.
- The tool refuses a step that has a missing or wrong value. Each refusal says what is wrong and how to fix it.
- The tool runs the test commands that you give it. It reads their reports. It does not decide whether a test is right.
- An **independent reviewer**, another agent, judges the **candidate**. The candidate is the change as it stands. The reviewer records a **verdict**.
- Where the size is examined (by default M and L), an **examiner** judges the change from the user's side after the handoff.
- The tool does not call a model.

Terms used in this guide:

- **Lane.** A git worktree on its own branch, `lane/<feature>`. It sits in `lanes/<feature>` of your checkout. One lane holds one delivery.
- **Run record.** The journal of recorded steps, the review log and the answers. It lives in the lane's private git folder. It ends with the lane.
- **Workspace.** A scratch folder. It holds the schema, a copy of the skills, and the pre-feature baseline. Keep it under `$HOME/.cache/nwave/`. Never create it inside a checkout.
- **Candidate.** The change that the reviewer judges. It is a commit. When files are not committed, the candidate is a tree digest, and the packet prints a warning.
- **Verdict.** The reviewer's result for one candidate: accepted or rejected.

## Explanation: how nwexpress compares with nwdes and with working directly

| | nwexpress | nwdes | Working directly |
|---|---|---|---|
| Who runs the roles | One executor agent records every step. An independent reviewer judges the candidate. Where the size is examined, an examiner judges the change. | The root assistant runs a route of specialist roles: product owner, architect, acceptance designer, crafter, reviewer and examiner. Each role records with its own nwdes verbs. | The assistant or you. No recorded roles. |
| What is recorded | Steps and revisions in the run record. Decision files in the `nwexpress` folder of the lane's feature folder: REQUEST, summary, decisions and trace. The reviewer's answers and verdict. | Product, design, acceptance and craft facts in the handoff. Run records. Documents rendered from them. Reviews and examinations. | Git history only. |
| What survives | The commits of the change and the decision files you commit. The run record ends with the lane: after `lane reclaim`, the run verbs refuse. | The handoff and its documents in the feature folder. | Git history. |
| Choose it when | One bounded change that one executor can deliver. You need a reviewer's verdict on record, but not separate product and design roles. | The feature needs product or design decisions. Or it has several slices with shared decisions. Or it needs an examination of the whole feature. | A change so small that a record adds no value. The nwdes lane guide says that an isolated change keeps the same verification, review and examination duties ([use-lanes](../nwdes/use-lanes.md)). |

## Before you start

1. Check the tools. You need Python 3.11 or newer and git on the PATH. POSIX systems run every command. Native Windows support is not verified on a Windows system yet: the file writes use folder handles that are exercised only on a simulated platform, and the real-system tests are pending a run (`src/nwexpress/CHANGES.md` states the rest).
2. Check the trunk. The trunk defaults to `master`. If your trunk has another name, set `lanes.trunk` in `.nwave/config.json` of the repository.
3. Check the command. Run `nwexpress --help`. To run from a source checkout without installing, run `PYTHONPATH=src python -m nwexpress --help` from the checkout root.
4. Check the storage. `lane open` refuses a RAM-backed folder and a folder with less free space than the floor. The default floor is 10 GiB. Set it with `storage.min_free_gib` in `.nwave/config.json` or in `~/.nwave/config.json`.

Configuration files are JSON objects. A duplicate key is refused. The repository file `.nwave/config.json` wins over the global file `~/.nwave/config.json`.

## Reference: sizes and the steps each size makes due

You assess the size as S, M or L. Declare it with `nwexpress work set --size S --why "..."`. The size decides which steps are due. A step that is not due is not recorded.

The review and the examination of each size, by default (ADR-CORE-004 Amendment 7):

| Size | Independent review | Examination |
|---|---|---|
| S | on the delivery | none |
| M | on the delivery | one, on the complete feature |
| L | on each slice | one, at the end, on the complete feature |

A project changes the table in `.nwave/config.json`. `examine.sizes` lists the sizes that get an examination (default `["M", "L"]`). `review.slice_sizes` lists the sizes whose review runs per slice (default `["L"]`). A size reviewed per slice needs an accepted verdict for each slice before `nwexpress slice next` starts the next one; any other size is reviewed once, on the delivery, before the handoff. `nwave-ai rigor --examine-sizes S,M,L` and `nwave-ai rigor --review-slice-sizes S,M,L` set the two lists, and `nwave-ai rigor --show` prints them with their source.

To get back the sizes of before this change, set both keys: `examine.sizes` to `["L"]` and `review.slice_sizes` to `["M", "L"]`. Setting `examine.sizes` to `["L"]` alone is not enough: size M would then have no examination and a review on the delivery, not the per-slice review it had before.

| Step | S | M | L | What the step records |
|---|---|---|---|---|
| `oracle` | yes | yes | yes | The request sentences mapped to promises and tests. The RED run. |
| `design` | - | yes | yes | Owners of each rule, reuse, paradigm, boundaries and invariants. |
| `algebra` | - | - | yes | Equality and laws of the design. |
| `model` | - | - | yes | Whether a formal model is needed, and the model if it is. |
| `craft` | yes | yes | yes | The commits, the GREEN run and the scorecard. |
| `refactor` | - | - | yes | Refactor commits made after GREEN. |
| `probe` | - | - | yes | Edge cases run against the build. |
| `selfreview` | yes | yes | yes | Answers to the self-review rows. Required at M and L. |
| `handoff` | yes | yes | yes | The summary and what was not verified. |
| `examine` | - | yes | yes | The examiner's verdict on each fixed row. |

Notes:

- The review is not a step. Every size has it. Where the review is on the delivery (by default S and M), `handoff` is refused until an accepted verdict holds for the candidate on disk. Where the size is examined (by default M and L), `examine` has the same rule.
- In interactive mode, the prompt stops for you at two pauses: after `oracle` and after `design`, at M and L. Answer with `nwexpress answer --feature F --repo-root R --author ID --text TEXT`.
- A request with more than one slice cannot be size S. See [Slices](#slices).

Other schemas, chosen with `nwexpress init --schema NAME`:

- `express-fix` for a bounded fix. It has two steps, `fix` and `craft`. The reviewer answers six rows, FIX-1 to FIX-6.
- `express-refactor` for a change that keeps behaviour. It has five steps: `equivalence`, `arrival`, `craft`, `selfreview` and `handoff`.
- No `--schema`: the default schema, with the steps in the table above.

## How-to: one request from file to merged lane

This example delivers the feature `greet`, at size S. The request is "Greet a user by name." The commands are real. The values are examples: replace them with yours. Run everything in the lane, except the merge, which the root runs in the checkout.

### 1. Open the lane

```
cd <checkout>
nwexpress lane open --repo-root <checkout> --feature greet --base HEAD
cd lanes/greet
```

The output names the worktree and its branch, `lane/greet`. `--base` names the commit that the delivery starts from. Declare it. Do not guess it.

If `master` moved after you opened the lane, merge it into the lane now:

```
git merge master
```

Merge trunk before any evidence is made, never after.

### 2. Start the run

```
nwexpress init --feature greet
```

Run this in the lane. `init` creates the workspace and records the base commit. A second `init` for the same feature is refused, so the recorded work is kept.

### 3. Write the request

Write two short text files: `problem.md` and `acceptance.md`. For example, `acceptance.md` holds one sentence:

```
The function greet returns "Hello, " followed by the name it is given.
```

Then write the request:

```
nwexpress request --feature greet --card t-NNNN --title "Greet a user by name" --problem problem.md --acceptance acceptance.md
```

- `--card` takes a card id: `t-` followed by four or more digits. Replace `t-NNNN` with the id from your own tracker. Separate several ids with commas.
- If `request.domains` is `required` (the default), an acceptance sentence that contains `every`, `all`, `each`, `any`, `never`, `always`, `none` or `whole` must also contain `[domain: ...]`. Otherwise `request` refuses it.
- `request` checks that each part is present and readable. It does not judge the quality of the text.
- `request` writes `REQUEST.md` into the `nwexpress` folder of the lane's feature folder. That folder is the one that `nwdes.feature.directory` names. Commit this file with the change.
- Add `--force` to replace a request that already exists.
- `--scratch DIR` names the scratch folder the request declares. Without it, the workspace's `.scratch` folder is declared.

To give the request more sections, use `--deliver FILE` and `--decisions FILE`. Use `-` to read one section from standard input.

### 4. Declare the size

```
nwexpress work set --feature greet --size S --why "One function and one test. One sentence of behaviour."
```

`--why` takes one sentence. To lower a size later, the owner must give `--owner-note` and `--author`.

### 5. Print the executor prompt

```
nwexpress prompt --feature greet --request <path to REQUEST.md, relative to the lane> --mode auto
```

`--mode` is required. Use `auto` for a plain run. Use `interactive` when the owner must answer at the pauses. The printed text goes to the executor **unchanged**. You may give the executor the path of a file that holds the text, because the bytes stay the same. Do not edit the text.

To refuse the optional Jev service for this run, add `--jev unauthorized`. See [Understanding Jev](../understanding-jev.md).

### 6. The executor records each step

Ask the tool what to do next:

```
nwexpress next --feature greet --repo-root .
```

`next` prints the step to record, its fields, and the skills to read before it. `status` prints each step with its revisions. Follow `next` until every due step is recorded.

Record the oracle. The RED run must fail. The tool runs it on the pre-feature tree, with the test file copied over it. The file must exist before this step.

```
nwexpress record oracle --feature greet --repo-root . \
  --item request=<path to REQUEST.md, relative to the lane> \
  --item 'promises=P1: greet returns "Hello, " followed by the name it is given.' \
  --item 'sentence_map=S1 => P1' \
  --item 'scenarios=SC1 | P1 | GIVEN the name "Ada" | WHEN greet is called with "Ada" | THEN the result is "Hello, Ada"' \
  --item 'conflicts=S1 | NONE | the repository has no greet function, so no existing behaviour contradicts the sentence' \
  --item 'mapping=P1 => test_greet_uses_the_name' \
  --item 'covers_scenarios=SC1 => test_greet_uses_the_name' \
  --item 'interfaces=I1: greet(name), the public function of the greeter module' \
  --item 'matrix=I1.empty => n/a: the request names no rule for an empty name' \
  --item 'matrix=I1.unknown => n/a: the function takes any text' \
  --item 'matrix=I1.malformed => n/a: the function takes any text' \
  --item 'matrix=I1.dependency-gone => n/a: the function uses no other module' \
  --item 'matrix=I1.repeated => n/a: the function keeps no state' \
  --item 'matrix=I1.concurrent => n/a: the function keeps no state' \
  --item 'matrix=I1.crash => n/a: the function writes no file' \
  --item 'laws=LAW0 | none: the function has no state, no protocol and no concurrency' \
  --item 'messages=MSG0 | none: the request names no error message' \
  --item tests=tests/test_greeter.py \
  --red 'python -m pytest tests/test_greeter.py -q --junitxml=.scratch/red.xml' \
  --item results=.scratch/red.xml
```

The example uses a Python project. Replace the test command with the command your project uses. The report must be a JUnit XML file. The tool deletes an earlier report at the same path before the run.

Record the craft. The GREEN run must pass. The scorecard command runs the mechanical checks of your project and compares them with the pre-feature tree:

```
nwexpress record craft --feature greet --repo-root . \
  --green 'python -m pytest tests/test_greeter.py -q --junitxml=.scratch/green.xml' \
  --item results=.scratch/green.xml \
  --scorecard 'python -m ruff check greeter tests'
```

Record the self-review. At size S, the answers are optional:

```
nwexpress record selfreview --feature greet --repo-root .
```

Render the decision files and commit the change. Do not use `--no-verify`. The commit hooks decide whether a message is acceptable.

```
nwexpress document --feature greet --repo-root .
git add -A
git commit -m 'feat(greet): greet a user by name'
```

Use the commit type that matches the change. The packet refuses a lane commit whose type is `feat`, `fix`, `perf` or `refactor` when that commit changes only documents. Use `docs` for such a commit.

### 7. Freeze the candidate and get the verdict

Print the review packet:

```
nwexpress packet --kind review --feature greet --repo-root .
```

The packet prints the questions and freezes the candidate. The candidate is `commit:<hash>` when nothing is uncommitted. Below the questions, the packet prints a filled command for each answer. Start the independent reviewer and give it the packet. The executor does not answer the reviewer's questions.

The reviewer answers each row and records the verdict:

```
nwexpress review answer set --feature greet --repo-root . --subject <identity, as the packet prints it> --question <row id> --answer yes --locator <PATH:LINE>
nwexpress review close --feature greet --repo-root . --reviewer <reviewer id> --candidate <identity, as the packet prints it>
```

- A `no` answer needs `--expected` and `--observed`. A case row also needs `--red`.
- A `not-judged` answer needs `--reason`.
- `review close` derives the verdict. It records no verdict that the reviewer chooses. If a binding row has no answer, the result is incomplete. If a binding row is `no`, or an open danger finding stands, the verdict is rejected. Otherwise it is accepted.

### 8. Hand off

Record the handoff only after the verdict is accepted:

```
nwexpress record handoff --feature greet --repo-root . \
  --summary 'greet returns "Hello, " followed by the name it is given. One test states this.' \
  --item 'not_verified=names with spaces or accents, which the request does not mention'
```

The tool checks each claim in the summary against the change. If the project declares checks in `.nwave/prereview.json`, the handoff runs them.

Check that the lane has no uncommitted file:

```
git status
```

### 9. Merge and remove the lane

The root is the only writer of trunk. From the checkout:

```
cd <checkout>
git merge --no-ff lane/greet
nwexpress lane reclaim --feature greet --repo-root <checkout> --trunk master
```

`lane reclaim` removes the worktree, the branch and the workspace. It refuses while the lane holds an uncommitted file, a commit that the trunk does not hold, or an ignored path that no rebuildable rule admits. It lists every blocker in one pass, each with its fix. Nothing is removed while a blocker stands.

After the lane is removed, the run verbs refuse. The history of the change stays in git.

### Clearing stale lane temporary folders

A lane's test runs write into its lane temporary folder under `~/.cache/nwave/lane-folders/<project>-<id>/<lane>`. Reclaim and `nwdes lane integrate` remove it when they close a lane. A lane closed with plain git leaves it behind. To find those folders, run the listing from the main checkout of the project:

```
nwexpress lane folders --repo-root <checkout>
```

Each line names a folder, its state, its size in bytes and its age in whole days. `STALE` means no worktree of its name is registered in git, no readable process has it as its working directory, and no unreadable working directory could hold it. `STALE-UNPROVEN` means the same, except that some unreadable working directories could hold it; the line prints how many. `IN USE` names a folder a readable process holds. `UNDECIDED` names a folder whose worktrees cannot be known from this checkout, or whose size or age cannot be read in full, with the reason; a folder of another project is undecided here, so run the listing from that project's own checkout. A folder whose size or age cannot be read in full is `UNDECIDED` and its line gives `size=unknown age=unknown`: a directory that cannot be listed, a file that cannot be measured, or a file that vanishes while it is read. A folder of a live lane is not listed. If a lane folders root or project folder cannot be listed, the listing stops with a refusal that says what to do, rather than leave folders out.

The listing reads the working directory of each process it can see, and counts each one it cannot read. A process of another user whose working directory cannot be read is counted as one that could hold the folder, unless the folder's path denies that user: some folder from the lane folder up to the root grants no execute to group or others, and either is not owned by that user or has no owner execute. Such a process is ruled out, and each folder line prints how many were ruled out as a figure of its own, apart from the count that could hold the folder; a zero in the count never means that no foreign process exists. A folder that a count above zero could hold is `STALE-UNPROVEN` with that count printed, and it is never `STALE`. The rule has two limits. A process of uid 0 can pass any mode, so root's unreadable working directories are always counted. Owner decision of 8 Dec 2026: a folder can be `STALE` while an unreadable process that entered it before its permissions were restricted still holds it, because the mode bits cannot show such a process. The owner accepted this as a change of the no-process criterion; the record is `docs/feature/fix-lane-folder-removal/nwexpress/owner-amendment.md`. To read as many working directories as the system allows, run the listing as root, keeping the owner's home folder so that the owner's cache is the one read: `sudo -E nwexpress lane folders --repo-root <checkout>`.

The listing never deletes a folder. Clearing the folders it names stays with the root, by name, after the owner's go: the root removes each folder listed as `STALE` or `STALE-UNPROVEN`, by its full path, one at a time. The owner decided this on 7 Dec 2026, because the check-then-remove race cannot be closed without a platform call. A folder of a live lane is never listed, so it is never named for removal.

The listing is a snapshot of one moment. The states, sizes, ages and counts describe the folders and processes when it runs. A lane opened or closed later, and a process that starts or exits later, are not in it, and the count of unreadable working directories can change from one run to the next. Before removing a folder by hand, check its name, size and age on its line, check that you are not working in it, and run the listing again.


## How-to: when the reviewer rejects the candidate

1. Fix each finding. Commit the fix. Print a new packet with `nwexpress packet --kind review`. A verdict holds for one candidate only, so the new candidate needs a new verdict. The reviewer answers the new packet.
2. Find the steps that a fix made stale with `nwexpress status`. Then run `nwexpress replay --feature greet --repo-root .`. The tool records each stale step again, in schema order, from the submission it kept. A step that relies on a re-recorded step stays stale until you record it again.
3. Count the rounds. The default round limit is 2. You may set `review.max_rounds` from 1 to 5, in `.nwave/config.json`: `{"review": {"max_rounds": 2}}`. When the rejected rounds reach the limit, a new packet is refused. It is accepted only with `--class-decision TEXT`, of at least 30 characters. This does not apply when `review.class_decision` is `optional`. Then the owner decides.
4. A danger finding blocks an accepted verdict while it is open. Record the observation first, with `nwexpress review observation add --text TEXT`. Then record the finding with `nwexpress review finding add`. The finding's `--floor` is `loss`, `silent-wrong` or `security`. Its `--observation` is the id of the observation, such as R1. Its `--owner` is `oracle`, `design`, `implementation` or `product`.

## Explanation: the review packet and the verdict

- A verdict holds for one candidate. The verdict does not carry to another commit. A commit after the verdict, even a document-only commit, needs a new packet.
- The packet freezes the candidate. It prints `commit:<hash>` when nothing is uncommitted. Otherwise it prints `tree:<digest>` and a warning.
- The packet prints the size of a commit: production lines, test lines and files. It is a signal for splitting the work. It is not a limit.
- The reviewer answers the questions. The tool derives the verdict from the answers. The reviewer cannot pick the verdict.

## Slices

### Explanation: what a slice is

A **slice** is a thin vertical increment of value. A person can see it or test it on its own. A slice goes through every layer that one user action needs. Its result is observable from outside.

Method: elephant carpaccio. Cut the feature into thin slices, not into layers. A layer is not a slice. Examples of things that are not slices:

- "the parser" alone
- "the storage layer" alone
- "the API contract" alone
- a mocked interaction

Put technical groundwork into the thinnest slice that also shows value. Or name the groundwork as a dependency that the owner accepts. Order the slices by dependency. A slice may build on the plumbing of an earlier slice. The plumbing itself is never the value.

A feature has one walking skeleton: one thin end-to-end path. Later slices extend that path. They do not start a new skeleton.

### How-to: declare and deliver slices

Add a `## Slices` section to the request file. Use one numbered line for each slice. Indent a line to continue the slice above it:

```
## Slices

1. A user who gives a name gets a greeting with that name.
2. A user who gives no name gets a refusal that asks for a name.
```

The `request` command has no option for slices. Add the section by hand. Then declare the size and the slices together:

```
nwexpress work set --feature greet --size M --why "Two slices of one greeting path." --request <path to REQUEST.md>
```

To declare the slices alone, use `nwexpress slice plan --feature greet --repo-root . --request <path to REQUEST.md>`.

Then:

- A request with one slice, or none, records no slice plan. The delivery runs as before.
- A size S request with more than one slice is refused.
- `nwexpress status` prints the current slice first, for example `slice 1 of 2: ... (in review)`. Each state is `not in review`, `in review` or `accepted`.
- When the reviewer accepts the current slice, start the next one:

```
nwexpress slice next --feature greet --repo-root .
```

`slice next` refuses while the slice has no accepted verdict for the candidate that is checked out. It records the accepted candidate and prints `slice 2 of 2`.

- The packet for slice 2 prints the difference since slice 1 was accepted. Slice 2 is reviewed on that difference.
- Steps are not scoped per slice. A later slice records a step again as a new revision. Record the reviewer's close for the current slice before you record the steps of the next slice.

The prompt for an M or L request with no slices prints the line `propose slices`. The tool never splits a request by itself.

## Swarm: several lanes at once

A swarm runs several lanes at the same time. Each lane has one executor. The root stays the only trunk writer. The rules for nwexpress lanes are the same as the rules for nwdes lanes. The differences are named below.

- **One lane per feature, one executor per lane.** Open each lane with `lane open` and a declared `--base`. A lane writes only inside its own worktree. A lane may start on the tip of another lane's branch when its slice needs that code. It merges trunk only after that slice is on trunk.
- **Compose before evidence.** The root merges trunk into each lane before any evidence is made, with `git merge master` in the lane. It never merges after.
- **Review per candidate.** The root starts the reviewer when a lane's candidate is committed and its packet is printed. The reviewer never moves or resets a lane branch.
- **Integrate one lane at a time.** The root merges with `git merge --no-ff lane/<feature>` in the checkout. Then it runs `nwexpress lane reclaim`. nwexpress has no integrate verb.
- **Capacity.** Every command field of a step runs through the account test queue, `nwave-ai tests run`. Each command has 300 seconds from the moment it starts. The wait in the queue does not count. Two accounts on one machine have two queues, and they do not coordinate. Lane open refuses a folder that is RAM-backed or short of free space. For the capacity rules that apply to both tools, read [Run features in parallel](../nwdes/throughput-and-swarm.md).
- **Round limits.** Each lane's review stops at `review.max_rounds` rejected rounds. Then a new packet needs a class decision. Then the owner decides. See the rework section above.
- **Stalled executors.** An executor that ends its turn with a status report has stalled, and has not finished. Send it a message with the next step.

For lanes in nwdes, see [Run features in parallel](../nwdes/throughput-and-swarm.md). For slices in nwdes, see [slice](../nwdes/reference/slice.md) and [Deliver a feature](../nwdes/deliver-feature.md).

## Explanation: limits the tool states about itself

- **Presence, not quality.** The tool checks that the request parts are present and readable. It does not check that they are right.
- **Accidents only.** The trunk guard stops accidental updates of trunk from a delivery worktree. It is not a lock. A process can still update trunk with `git -c core.hooksPath=...`. The recovery is the trunk's reflog and the rule of one trunk writer.
- **No proof.** The tool runs your commands and reads their reports. It does not prove a property. The reviewer judges whether the tests are sufficient.
- **RED must fail.** The tool accepts the RED run only when each mapped test fails on the pre-feature tree. A mapped test that passes there is refused.
- **No shell.** A command field runs without a shell. An operator that a shell would act on is refused before anything runs. These are `&&`, `||`, `;`, `|`, a redirection, a newline, and a `$` or a backtick outside single quotes. Write one invocation per field. Record each further check as its own revision.
- **Time limit.** A command has 300 seconds from its start. A pre-review check has 3600 seconds.
- **Examination level.** The default examination level is `standard`: two examinations and one repair round. The other levels are `quick` (no repair round) and `extended` (two repair rounds). Set the level with `examine.level` in the configuration.
- **Storage.** The default free-space floor is 10 GiB. The forbidden file system types are `tmpfs` and `ramfs`.
- **Jev.** Jev never blocks a step. The optional `typesafe` field of `craft` records the Jev outcome. See [Understanding Jev](../understanding-jev.md).
- **Scratch.** A workspace is scratch. Keep it under `$HOME/.cache/nwave/`, never inside a checkout. The run record ends with the lane.

## Reference: commands

| Command | Use it to |
|---|---|
| `init` | Create the workspace and record the base commit. Run once per feature. |
| `request` | Write `REQUEST.md` from the standing template and the sections you give. |
| `lane open` | Open a delivery worktree on `lane/<feature>`. |
| `lane reclaim` | Remove a finished delivery when nothing in it would be lost. |
| `work set` | Declare the size, and the slices when the request has them. |
| `slice plan` | Record the slices of a request. |
| `slice next` | Start the next slice after the current one is accepted. |
| `prompt` | Print the executor prompt. Use `--mode auto` or `--mode interactive`. |
| `next` | Print the next step to record, with its fields and skills. |
| `record` | Record one step. Scalar fields are `--NAME VALUE`. List and path fields are `--item NAME=VALUE`. |
| `status` | Print each step with its revisions. |
| `answer` | Answer the question at a pause in interactive mode. |
| `packet` | Print the review packet and freeze the candidate. |
| `review answer set` | Record the answer to one row of the packet. |
| `review close` | Record the verdict, which the tool derives from the answers. |
| `replay` | Record the stale steps again from their kept submissions. |
| `document` | Render `summary`, `decisions` or `trace` into the feature folder. |
| `export` | Print the journal as one JSON array. |
| `kit status` | Compare the installed skills with the checkout. |

Run `nwexpress <command> --help` for the full flag list of each command.

## Not verified

These points are not confirmed by a run. Check them before you rely on them.

- The commands and flags in this guide are checked against the tool's declared help. Run `nwexpress <command> --help` to confirm each flag in your version.
- The order of `document` and the candidate identity is not confirmed. A document commit after a verdict may change the candidate. Check the packet after such a commit.
- The location of `REQUEST.md` is not confirmed. The help says "in the workspace". The code writes it to the `nwexpress` folder of the lane's feature folder.
- Whether a later `request --force` keeps a hand-added `## Slices` section is not confirmed.
- The statement that the tool calls no model is not confirmed by a test.
