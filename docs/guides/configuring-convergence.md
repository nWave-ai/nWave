# Configuring nWave for convergence

Three rules make a delivery converge: a rejected review gives a reason, a new candidate after the review limit gives a decision on its class, and a quantified acceptance sentence names its domain. Each rule is a configuration key. Each key is `required` when nothing is declared. The word `optional` is the explicit opt-out.

## The three keys

| Key | What it does | Default | Opt-out | Read by |
|---|---|---|---|---|
| `review.basis` | A rejected verdict must give one or more reasons from the closed list (`regression`, `acceptance-sentence`, `new-loss`, `verification-invalid`). | `required` | `"optional"` | the verdict command of the single-lane route, and `nwdes review close` |
| `review.class_decision` | Once the rejected rounds reach `review.max_rounds`, a new candidate needs `--class-decision` of at least 30 characters. | `required` | `"optional"` | the packet command of the single-lane route |
| `request.domains` | An acceptance sentence with `every`, `all`, `each`, `any`, `never`, `always`, `none` or `whole` must name its set as `[domain: ...]`. | `required` | `"optional"` | the request command of the single-lane route |

Only `required` and `optional` are valid words. Any other word makes the command refuse and name the file and the key.

## Where a key is declared

- The project file `<repo>/.nwave/config.json`. It wins.
- The global file `~/.nwave/config.json`. It applies to every project that does not declare the key.

Each key goes inside its object: `review.basis` and `review.class_decision` inside `"review"`, and `request.domains` inside `"request"`.

## Which tier wins

The project file is read first. If it declares the key, its word is used. If it does not, the global file is read. If neither declares it, the key is `required`.

## What each refusal means and how to fix it

**A rejected verdict without a basis.** The verdict command of the single-lane route refuses it, and so does `nwdes review close`. The verdict needs a basis with a word from the closed list. Fix: add the basis, for example `regression`. To allow a rejection without a basis, set `review.basis` to `"optional"`.

**A new candidate without a class decision.** The packet command of the single-lane route refuses a new candidate at the review limit that has no class decision. The new candidate needs a decision of at least 30 characters. The text names the class of the finding that keeps returning and what makes its next instance impossible by construction, or it records the decision to split the goal. To allow a new candidate without it, set `review.class_decision` to `"optional"`.

**An acceptance sentence without a domain.** The request command of the single-lane route refuses a sentence that holds a quantifier and names no domain. The refusal names each sentence, its number and the quantifier word it holds. Fix: write the set in the same sentence, for example `Every refusal states WHAT [domain: the refusals listed in design.md]`. To allow sentences without a domain, set `request.domains` to `"optional"`.

**A legacy commit hook that would be overwritten.** The clone command of the single-lane route refuses to replace a hook that is not its own. The refusal prints one `mv` command that moves the legacy hook to a free name next to it. Run that command once, then run the clone command again. The refusal itself moves nothing.

Each refusal of a lever prints its opt-out on its own line, `OPT-OUT:`, after the `HOW:` line. The line names the key, the word `optional` and the two files.

## Example

This project opts out of all three rules. Its `<repo>/.nwave/config.json` holds:

```json
{"review": {"basis": "optional", "class_decision": "optional"}, "request": {"domains": "optional"}}
```

With `request.domains` set to `"optional"`, a request whose acceptance sentence says `Every refusal states WHAT.` is written without a domain and the request command exits 0. Remove the `request` part of the file and the same command refuses with exit 2 and names `S5 [every]`.

## The command that shows the effective setting

No command in this release prints the effective value of `review.basis`, `review.class_decision` or `request.domains`. To find the value, read the project file first, then the global file, as described above. [not verified: a command that prints the effective value does not exist in this release; a request for one is recorded for the root]
