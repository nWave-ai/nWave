Card: {card}

# {title}

## The problem

{problem}

## What to deliver

{deliver}

## Owner decisions

{decisions}

## Acceptance

{acceptance}

## Declared test changes

{test_changes}

## Limits and process

Declared scratch folder: {scratch}

That folder is the reviewer's; do not write in it. Ends when a tool check refuses the violation.

Do not read or edit any file outside your lane. Ends when a tool check refuses the violation.

Scratch: write scratch only in <lane>/.scratch, the folder inside your delivery worktree. Git ignores it, and it is removed with the delivery. Ends when a tool check refuses the violation.

Run tests only through `nwave-ai tests run`, never with a file lock and never with a bare pytest: run the files your change selects, run a whole test folder once before READY, delete your base temporary folder after each run, and keep to the owner rule: minimize test execution time and disk use. Ends when a tool check refuses the violation.

Never skip the hooks, by any means. If a hook blocks you, fix its cause; if you cannot, stop and tell the person what the hook said. Commit through all hooks, with the conventional commit type that the acceptance section names. Never use BREAKING CHANGE. Ends when a tool check refuses the violation.

A commit that changes only documents, evidence or records is docs or chore, never feat, fix, perf or refactor; a commit that changes only tests is test. Ends when a tool check refuses the violation.

The lane must have no uncommitted file before you stop. Ends when a tool check refuses the violation.

Generated delivery documents carry the machine's home path (known defect, card t-0512). Apply one literal rule to them: the home folder string becomes ~ and the account name becomes <account>. Never edit them by hand. Search the staged files for /home/, the account name and private product names before you commit.

## Evidence

The RED evidence is a JUnit report of a run of the new tests failing on the base commit. Keep it where the executor declares it, in the workspace, not in docs/feature. Name the base commit and the candidate commit beside it in the closing record.

## Outputs you owe in the closing record

- Name the tier of each new test: unit (at most 10 ms) or integration (within seconds). A test you did not run has no tier claim. Ends when a tool check refuses the violation.
- A list of what was not verified, one line each. Ends when a tool check refuses the violation.

When the candidate is committed and clean, print the review packet with the full commit hash read from git log. Never take the hash from memory or from a report. Then start the independent reviewer and talk to it directly: while a review is open, do not edit, commit or record in the lane. You fix the findings and print a new packet until the review is accepted or an owner decision is needed. Ends when a tool check refuses the violation.
