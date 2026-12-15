---
description: 'Use when a bounded change must be delivered with recorded steps, an independent review and, for the sizes the project examines (M and L by default), an examination, without opening an nwdes lane; it is not the spine and not nwdes. It needs the nwexpress tool on the PATH of the installed nWave (check it with nwexpress --help), and every size keeps an independent review.'
argument-hint: '[interactive] [request or request-file]'
---
# NW-EXPRESS

Express mode: one executor agent delivers one Request end to end, recording each
step through the `nwexpress` tool. The steps are oracle, design, model, craft,
refactor, probe, selfreview, handoff and examine. The public oracle comes
before code. The executor orchestrates its own delivery, its review cycle included. The host prepares the run, gives the printed prompt to that one executor, and waits for one result from the executor. The host does not do the executor's work, and no packet, finding or answer goes through the host.

## Argument

- First word `interactive` selects interactive mode; anything else selects auto mode.
- The rest is the request text or the path of a request file.
- No request given: ask the person for it in one question, then continue.

## Procedure

1. Find the tool: `command -v nwexpress`. If it is missing: WHAT, the tool is not
   installed for this machine; WHY, the nWave installation does not provide it on
   the PATH; HOW, reinstall nWave with pip, open a new shell and check again.
2. Lane: from the project root, open the delivery lane for the feature with the base at HEAD (`nwexpress lane open --help` lists its options). It makes the git worktree `<project root>/lanes/<name>` on the branch `lane/<name>`; the run record of the delivery lives under the git folder of that worktree, never in the project tree. The request file is written into the lane in step 4.
3. From inside the lane (git on the PATH; the pre-feature baseline is the commit the lane was opened at), run `nwexpress init` for the feature with the run's mode (`nwexpress init --help` lists the options). It uses the shipped
   current schema, so it needs no schema name or path.
   Before step 4, prepare the acceptance sentences. For every output a sentence promises that the base already produces (refusal text, bytes, a count, an order), run the command on the base commit and put the command and its output in the request file: a path that was only read is not feasible yet. An output the change creates is an expected result: the sentence names the check that observes it after the implementation. A sentence with "every", "any" or "never" states its closed domain (a finite list, a generator with bounds, or a law with its scope) and its check. A slice of pure functions carries the totality clause: each bound public entry point, each argument position and a named list of hostile objects (raising `__eq__`, `__hash__`, `__repr__`, huge integer, recursive list, `None`) return a decision and never raise. Name the contract folders to run once before READY from `nwave-ai tests select` on the touched paths; templates select the bundle-size and legacy-fixture tests.
4. From the lane, write the request file with `nwexpress request` for the feature (`nwexpress request --help` lists its sections and checks).
   `nwexpress request --help` names its optional sections; `-` reads one section from stdin.
   Put the specifics in it, never retype the standing block: the verb writes it from its one template.
   The verb writes REQUEST.md into the feature folder of the lane and prints its path. Then, from the lane, run `nwexpress prompt` for the feature with that file and the run's mode (`nwexpress prompt --help` lists the options): a verb that writes the run record refuses a root that is not the lane.
   It prints the executor prompt. Keep specifics in the request file, not in the prompt.
5. Give the printed text, unchanged, to ONE executor agent: the nWave crafter
   agent, or the functional crafter when the project paradigm is functional.
   Do not edit or summarise it. Giving the executor the path of the file that holds the
   printed text is allowed, because the bytes stay identical. Any other change is not
   allowed: no summary, no shortened line, no replaced block and no added note, because
   the executor works only from the exact text the template renders.
6. The executor records its steps with `nwexpress`; `nwexpress status` shows progress. `nwexpress document` renders the summary, which it writes into the feature folder of the lane as `nwexpress/summary.md`; commit that file with the change, as `lane integrate` refuses an untracked file. `nwexpress document --help` names the kind that gives the summary.
7. Wait for one result from the executor: a merge-ready report (lane, candidate identity, rounds, one line) or a decision that needs the owner. Meanwhile the independent reviewer and, where the size is examined, the examiner talk directly to the executor, and while a review is open, the executor does not edit the lane.

## Readable output (interactive mode only)

Before step 4, read `documents.readable_brief` from the project `.nwave/config.json`,
then the global `~/.nwave/config.json`; the project value wins. When neither file declares
it, the built-in default is enabled in `en`. Skip this section in auto mode and when the
resolved `enabled` is not true. When it is true, append this to the request file, with the
language from the setting:

```text
Readable output is on, language <language>. Before you record a decision or a diagram,
read the skills nw-diagram and nw-doc-as-artifact. Write each decision as a title of
at most 8 words, a colon, then the reason. Draw each diagram under the rules R1-R12.
```

When the executor has recorded the design step, ask the nWave documentarist agent for
ONE round: it reads the request file and the workspace records and returns numbered
questions, each citing a decision id or a diagram. Give them to the executor in one
message. The executor answers once, by recording the correction at its source and citing
the id. Run no second round. The documentarist presents decisions; it records none.

## Sizes and pauses

A delivery declares its size before its first record: `nwexpress work set --feature <name> --repo-root <lane> --size S|M|L --why '<one sentence>'`. The size decides which steps are due, and `nwexpress status` shows the size and the steps it skips.

| Size | Steps due |
| --- | --- |
| S | oracle, craft, selfreview, handoff |
| M | oracle, design, craft, selfreview, handoff, examine |
| L | oracle, design, model, craft, refactor, probe, selfreview, handoff, examine |

A step the size does not make due is refused with what, why and how. Closing (handoff where the review is on the delivery, examine where the size is examined) is refused while a due step is not recorded, and the refusal names the missing steps. The sizes are the project's `examine.sizes` and `review.slice_sizes` in `.nwave/config.json`; the built-in lists are examine in M and L and a per-slice review in L, and `nwave-ai rigor --show` prints them. A size can be raised at any time. Lowering needs `--owner-note` and `--author`, the owner's note and id, and the status keeps both. The independent review of a review cycle is recorded by `review answer set` and derived by `review close`, with no free-text item. In M and L the selfreview step also needs the seventeen review answers; in S the independent review alone is the whole self-review.

A workspace made from a schema without sizes has every step due, `size` is refused, and its records are unchanged.

## Interactive mode

Interactive mode asks the person at pauses only: size M after oracle and design, size L after oracle, design, craft and examine, and size S never. While the workspace waits, `nwexpress status` prints `awaiting person after '<step>': <question>`, and no record of the next step is accepted until the person answers with `nwexpress answer --feature <name> --repo-root <lane> --author <id> --text '<answer>'`. The answer keeps its text and the id of the person who gave it. Give each question to the person in one message: context, your recommendation, the options each with its consequence, and one direct question, in plain language and without step codes. Steps without a pause go on without stopping. Never answer for the person.

## Auto mode

No pauses. The executor decides, records each decision and says so.

## Review: the executor runs the cycle

The executor runs the review cycle itself. When the candidate is committed and clean, it prints the review packet with `nwexpress packet --kind review --feature <name> --repo-root <lane>`: the identity of the candidate (the change as it is now), the base commit, the stale steps, any earlier verdict, and the command that records a verdict. It then starts the independent reviewer (agent nw-software-crafter-reviewer), or resumes the same reviewer for a later round, and talks to that reviewer directly. If its harness cannot start an agent, it asks the host once to start the reviewer and then talks to it directly. While a review is open the executor does not edit, commit or record in the lane.

- The identity is `commit:<hash>` when everything is committed. With uncommitted
  changes, or in a project without git, it is `tree:<digest>`, a digest of the files,
  and the tool prints a warning that says so.
- The reviewer answers each question the packet printed for the recorded size with
  `nwexpress review answer set --subject <identity> --question <id> --answer <yes|no|not-judged> --locator <PATH:LINE or id>`,
  adding `--expected`, `--observed` for a no, `--red <one command>` for a no to a case question (the tool runs it: it must fail on the candidate), and `--reason` for a not-judged.
- The verdict is derived, never chosen: `nwexpress review close --reviewer <id> --candidate <identity>`. It prints the outcome, the round line and each no. It refuses while a required question is unanswered or not-judged.
- A verdict holds for that identity only. If the candidate changes afterwards, the tool
  refuses a verdict that names the old identity, and status shows the earlier verdict as
  not holding for the new candidate. Run `packet` again and ask for a new verdict.
- A review converges on closed criteria (skill `nw-review`, Convergence). Each acceptance sentence states its domain and how it is checked: a finite list, a generator, or a structural law with its scope; "any" or "every" with neither has no last case. A finding names the class of its defect and lists every instance found in that round. A point outside the acceptance sentences and the applicable rules blocks only on the danger floor, with a red case: loss or corruption of data, a wrong result without a signal, a security defect, or a break of published behaviour.
- `packet` refuses to freeze when a commit from the base to HEAD names `feat`, `fix`, `perf` or `refactor` and changes only documents (files under `docs/`, or Markdown files). The refusal names each such commit by its short hash and subject and the type to use, `docs`; its HOW line rewrites those messages in one rebase. Run it as written, then run `packet` again. Commits that change source, that change no file, that change only tests, or that have no conventional release type are not refused.

## Rework: how a review correction is made

A correction does not start a new delivery. It is made in the same workspace, with
the same base.

1. The executor corrects the code, commits, and prints a new packet with `packet`: the new candidate is frozen.
2. The reviewer answers the questions the new packet prints for the candidate. A `no` names the
   expected and observed text and, for a case question, a red command that must fail on
   the candidate. A red command that passes or cannot start is refused.
3. The reviewer runs `review close` for the new candidate. The verdict is derived from the answers; a
   round is counted for it.

A verdict holds only for the candidate it judged. The answers are kept per candidate, so
an answer given for an earlier candidate does not count for the new one.

## Limits

- `nwexpress request` does not judge the quality of the sections. It checks that the card, title, problem, acceptance and scratch folder are given, that each section file is readable text, and that an existing REQUEST.md is replaced only with `--force`.
- `nwexpress` does not check who wrote an independent review, who answers a question or who
  gives the verdict: the ids are kept as given. The examine step (after `handoff`) records an examiner's id
  and one line per fixed row; the tool does not check that examiner's identity, does not
  run the rows' checks, and does not enforce the examine level's repair rounds (the nwdes
  examination enforces them). When it matters, a person or another agent reviews the
  result independently.
- The tool does not check that a verdict was recorded before the handoff or the
  examination, and the examine step does not name the candidate it examined. What the
  tool enforces is narrower: a verdict is recorded only for the identity frozen last,
  while the candidate still has it.
- The tool reads the candidate when a command runs. A change made between two commands
  is seen by the next `packet` or `review close`, not before.
- A `tree:` identity covers the files git lists (tracked and untracked, not ignored), or
  every file under the root when there is no git. It does not carry over to the commit
  made from those files: after the commit, run `packet` again.
- A `no` answer is kept with its text and its red run; a later answer to the same question for the same candidate replaces it.
- After a delta, the refactor step may be refused by the replay when the commits it
  named are no longer the last ones: record that step again by hand.
- Not proven: two tool commands at the same moment on one workspace beyond the
  workspace lock, and a crash in the middle of a write. The protocol model is checked by
  bounded random simulation, which is not a proof.
- Recording the handoff of a schema with `prereview = true` runs, once each, the quick checks the project
  declares in `.nwave/prereview.json` (named commands, each a list of words started without
  a shell; optionally one remote verification command, requested once per committed
  candidate and told the commit in `NWAVE_CANDIDATE`). A check that does not exit 0 refuses
  the record; with no file the summary says `no checks declared`, which is not a pass. The
  checks run on the work tree as it is at that record: documents generated afterwards are
  not covered. A workspace initialised with an earlier schema runs none, and `nwdes` runs
  none: its reviewer runs the declared verification commands itself.
- In interactive mode the executor obeys the protocol by prose; no tool checks it.
- One workspace keeps its first mode; a later prompt with the other mode is refused.
- The tool prints the skill directories each step names: from the `skills.directory` key of the global configuration
  (`$HOME/.nwave/config.json`) when a file sets it, else from `$HOME/.omp/agent/skills` when it exists, else from the
  checkout's skills folder. The tool reads no environment variable for this; set the key to the skills folder you work
  against when that is not the default.
- Only the host reads `documents.readable_brief`, and only in interactive mode. `nwexpress`
  does not read it, so no tool checks that the executor follows the readable-output block.
- The size is kept as declared; the reason is not checked. A lowering keeps the owner's note and id as given; the tool does not check that the id is the owner's.
- Probe cases run on the pre-feature tree with the change's test files copied over it. A case whose test file is in neither tree is could-not-verify, and is shown as such, not as a difference.
- A commit that changes only documents (Markdown, or files under docs/) does not stale a refactor. A commit that changes code after the named refactor commits does, and `status` says so with the reason.
- The examine pause appears only once the examiner records the examine step; the run stops there.
- Not proven: two `size` or `answer` commands at the same moment on one workspace, and a crash inside the atomic write of the size or answer file. The formal model of the gate is checked by bounded random simulation, which is not a proof; each of its invariants has a mutant that yields a counterexample.
