# The nwboard board

`nwboard` keeps the todo of one project: the cards to do, their status, and the deliveries that move them. It ships with nWave and works in any git project. Run it from the project folder, or from a lane (a worktree) of that project, which uses the board of the project's main checkout.

## Where the board lives

Each project has its own board, in its own folder:

```text
<project>/.nwave/board/todo.json
```

Two projects on one machine keep two boards. A run in one project never reads or writes another project or another checkout. Set `NWBOARD_HOME` to a folder to keep the board somewhere else. Use `--repo-root <project>` to name the project from any folder.

## The verbs a person needs

```sh
nwboard todo add --phase P1 --status ready --size S "write the guide"
nwboard todo list
nwboard todo start t-0001 --who me
nwboard todo done t-0001
```

Run `nwboard --help`, or `nwboard todo <verb> --help`, for every verb and option.

## WIP limits

The board warns when more cards of one size are in `doing` than the project allows. The limit of each size is set in `.nwave/config.json`; four is the default for L, M and S:

```json
{
  "work": {
    "wip": { "L": 4, "M": 4, "S": 4 }
  }
}
```

A value that is not a whole number of at least 1 stops the board with what, why and how to repair it.

## Sources that exist only where nWave itself is developed

Some sources exist only in the repository where nWave itself is developed. A project that does not have them is not an error: the board reads what the project has and names what is absent. The release candidate view, for example, says `no published release tag yet` when the project has no release tag.

## The separate board viewer

The web page of the board is the separate project `nwave-board`. It reads `.nwave/board/todo.json` read-only and draws it; `nwboard` is the only writer of that file.

## The store the viewer reads

The viewer reads two things and writes nothing: the file `todo.json` and the JSON that `nwboard todo board` prints. `nwboard` writes `todo.json` as a whole file, first to a temporary file in the same folder and then by rename, so a read sees a complete file. Next to it is `todo.lock`: every command that reads or writes the store, except `todo plan`, takes it exclusively for its whole read-decide-write.

`todo.json` is an object with three keys: `updated` (text, or null before the first change), `seq` (a whole number, the count of cards ever added) and `items` (a list of cards). Each card is an object with these fields:

| Field | Value |
| --- | --- |
| `id` | text, `t-` and four digits |
| `phase`, `text`, `title`, `updated`, `added` | text |
| `status` | one of `backlog`, `ready`, `doing`, `blocked`, `integrated`, `done` |
| `tag` | one of `tonight`, `later`, `none` |
| `size` | empty text, `S`, `M` or `L` |
| `note`, `who`, `epic`, `started_at`, `finished_at` | text, or null |
| `ordinal` | a whole number, or null |
| `delivery`, `commit` | text; present only on a card that a delivery moved |

The release section of the board JSON is the object under `release`: `tag`, `previous` and `range` (text, or null), `commits` (a whole number, or null), `candidate`, `done` and `could_not_verify` (lists of card ids) and `history` (an object from a release tag to the list of card ids that tag released).

A viewer may ignore a field it does not draw and must ignore a field this list does not name. `tests/nwboard/test_board_store_contract_for_the_viewer.py` reads a store written by the public commands with a reader that uses plain json and exactly this list, so a change of a field above fails that test before it reaches a viewer.

## What the refusal tests check

Every refusal of `nwboard` prints WHAT, WHY and HOW. The tests read the HOW line the board printed. Where the HOW names a command (`nwboard todo migrate`), an option and its value (`--phase P1`), a list of values (`one of backlog, ready, ...`) or an example (`such as {...}`), the test takes it from the printed text and runs it, and then checks that the state the refusal complained about is repaired. A HOW in prose, which asks the person to restore or correct a file, has no command to run: the tests check it by vocabulary and polarity only. Some clause of it must hold the repair verb and name the thing to repair, with no negation (`not`, `no`, `never` and the other words of a closed list) in that clause. That catches a HOW that says the opposite of the repair; it does not prove that the prose is right.
