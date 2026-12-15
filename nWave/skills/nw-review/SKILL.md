---
name: nw-review
description: Dispatches an independent reviewer for a durable authority, immutable oracle, candidate diff, charter set, or operational artifact.
user-invocable: true
argument-hint: '[owner] [repository-relative artifact or diff identity]'
---

# NW-REVIEW

Before diagnosing or assigning corrections, read `~/.claude/skills/nw-cross-cutting-invariants/SKILL.md`
and apply `delivery:trustworthy-baseline-and-repair-scope`. A blocking observation
requires attention; it does not alone authorize an independent repair.

Read `~/.claude/skills/nw-cross-cutting-invariants/SKILL.md` and apply `flow:findings-go-to-the-owner-directly` when exchanging findings or questions between roles.


Select the reviewer that owns the artifact class. Give it the actual
repository-relative artifact or actual diff, not copied prose.

Use the exact installed reviewer/examiner with the permitted evidence.
The examiner works from the user's point of view and supplied public contract
and observations; implementation source is not needed for that judgment.

Reviews leave the assessed artifact unchanged and remain adversarial. Every finding cites a file/line,
terminal command or exhibited counterexample. `APPROVE` requires the artifact
to survive every applicable check; missing or stale evidence is
`INDETERMINATE`, not approval.

The final reviewer owns selection and sufficiency of the touched-file selected tests.
It reuses a complete applicable native result (host or CI)
whose source, test, argv and runtime inputs are unchanged, citing its original operator
and run; it executes only missing or affected checks, once. Reuse never waives a check.

Review durable product/design authority at its owner, acceptance oracles with
the acceptance-designer reviewer, implementation diffs with the crafter
reviewer, charters with the PO reviewer, and platform artifacts with the
platform reviewer. A reviewer may veto but never silently repair the artifact.

Supply each finding's location, obligation, observation, remediation and correction
owner (oracle, design, implementation or product). Keep the assessed artifact/diff
identity and capability limits explicit. Missing evidence remains INDETERMINATE;
it never becomes an accepted review. Make the immutable evidence the review cites
available with the artifact before assessment. Send each completed finding directly
to its artifact owner through native messaging when available; when direct messaging is genuinely absent, the finding goes into the verdict of the route that runs the delivery (the kind verbs of the nwdes bundle, or the verdict command of nwexpress), and the owner reads it there.

## Convergence

A review converges only against a CLOSED criterion set. The rules below are all binding.

- **A verdict inside a delivery is a record of the route's tool.** When a nwdes or nwexpress delivery runs the review (it hands you a bundle from `nwdes prompt` or a packet from `nwexpress packet`), a verdict counts only when it is recorded with the commands of that tool: on the nwdes route, the kind verbs of the bundle; on the express route, the verdict command that `nwexpress packet` printed. A report in chat is not a record: it has no round count, class decision or frozen candidate. A reviewer inside such a delivery that was handed no bundle or packet says so in its first line and issues no verdict. A review outside such a delivery (research, agent or skill forging, an ad-hoc artifact or diff) has no tool to record with and is answered in chat; the missing bundle is not a reason to refuse it.

- **Declared before, not chosen during.** The dispatcher states the original agreed
  value and the closed criteria in the dispatch. The reviewer first checks that the
  criteria preserve that value, then judges the declared set. Where an executable
  reference model exists, the set is "the surface agrees with the model" plus the
  named suites; anything outside it is not review material. A criterion the reviewer
  invents mid-review is out of scope, however true it is.
- **Classify against the request.** Judge agreed behavior, required quality and
  delivery obligations, and regressions caused by the request's work. Apply the
  shared repair-scope clause to safety-net failures and uncertain relevance.
  Independent improvements are notes, not automatic same-slice corrections.
- **Preserve the safety net.** A required failure cannot be waived. Its owner
  diagnoses and restores the required verification within the existing authority;
  independent redesign requires a scope decision, not an implicit repair chain.
  For public behavior corrections, compare existing coverage with the counterexample;
  invoke ATD only for uncovered behavior. After an owner's correction, the reviewer
  reassesses only the affected delta; notes alone do not require a review round.
- **Precise instruction repair is allowed.** Change the smallest instruction bytes
  that remove a proven contradiction. State measurable claims in executable checks
  where one exists; prose may state role boundaries, ownership, or remediation.
- **Cite the obligation.** A finding cites the approved obligation or applicable rule it is measured against. Any other point, however true, is a note or a proposal in the summary, never a blocking finding. This applies the closed criteria above; it adds no criterion.
- **Blocking needs a red case.** A finding blocks only with a red case (a command or counterexample that fails now and must pass after the fix) showing a user-visible wrong behaviour, a violated explicit requirement, or a regression caused by the work. A finding about the form of evidence (counts that disagree, a missing or reworded table, a receipt's wording, a label) is a note, unless it contradicts a behavioural claim the artifact makes. A finding is raised once; the reviewer reads a recorded check before asking to repeat it.
- **A criterion must be closable.** Before the review starts, check that each obligation states its domain and how it is checked: a finite list, a generator, or a structural law with its scope. A general property ("never writes outside the root") is a good obligation when it names both; the check is in proportion to the risk, and no exhaustive list is required. An obligation with an open quantifier ("any", "every", "zero ... of any kind") that names neither has no last case, so each round can find one more. Ask its author for the domain and the check; judge the other obligations meanwhile. This is a criteria check; it is not a finding against the candidate.
- **A finding names its class.** A finding states the class of its defect (for example: "an observation that does not use the supplied port") and lists every instance of that class the reviewer can find in the same round, each with its location. The owner corrects the class, and the next round checks that correction. A new instance of a class that an earlier round already named is the same finding, still open; it is not a new finding.
- **A rejection names its basis.** A rejection gives one or more bases from a closed list, each with its red case: `regression` (a case the base passes and the candidate fails, shown against the base), `acceptance-sentence` (a case that breaks a sentence of the request's acceptance, whether or not the base has it), `new-loss` (the candidate loses or corrupts data the base kept), `verification-invalid` (a defect, also one the base has, that makes the required verification untrustworthy). A defect the base already has and no basis covers is a note with the base evidence, reported to its owner, who opens a card; it does not block by itself. The danger floor below still applies to it: a loss or corruption of data that the base shares is reported to the owner with the base evidence, and the owner decides under `delivery:trustworthy-baseline-and-repair-scope` whether it blocks this Request or is repaired in its own slice; the reviewer never accepts it silently. The verdict command of the single-lane route, with `--basis`, records the words, and unless the project sets `review.basis` to `optional` it refuses a rejection without them.
- **A refactoring slice that declares equivalence is judged against it.** A request that moves, consolidates or renames code and declares "behaviour identical to the base, except the rows of a declared deviation table" adds that sentence to its criteria, and each row names the incident it prevents. A defect the base already has and the slice does not worsen is not repaired inside the slice; the reviewer reports it with the base evidence and the owner opens a card. The applicable obligations stay in force: the danger floor, the required verification and the safety net (a failure of required verification is restored under `delivery:trustworthy-baseline-and-repair-scope`), and the slice's rework corrects everything the slice itself broke. A loss or corruption of data that the base shares goes to the owner as the basis bullet above says.
- **The round limit forces a class decision.** At the review round limit the next candidate is not another patch of the same finding: its owner states the class of the finding and what makes the next instance impossible by construction, or splits the goal. The packet command of the single-lane route, with `--class-decision`, carries that decision on the packet for the reviewer, and `nwdes prompt --class-decision` prints it in the reviewer's bundle (the line after the review rounds). Unless the project sets `review.class_decision` to `optional`, both refuse a new candidate at the limit without it; a commit already judged is not a new candidate, and below the limit nothing is asked.
- **A quantified sentence carries its domain.** An acceptance sentence with an open quantifier (every, all, each, any, never, always, none, whole) names its domain inside the sentence as `[domain: ...]`. Unless the project sets `request.domains` to `optional`, the request command of the single-lane route refuses a quantified sentence without one.
- **The danger floor always blocks.** Four defects block with a red case in any round, even when no obligation names them: loss or corruption of data, a wrong result given without a signal, a security defect (input, path, command or secret handling), and a break of behaviour that is already published. Cite this rule as the obligation. Nothing else outside the closed criteria blocks.
- **Good enough is a stop rule, the same for a person and for an LLM.** A review is finished, and the candidate is good enough, when every declared criterion is met and no blocking finding stands, that is, no finding with a basis from the closed list and a red case. A point outside that set is a note: the owner reads it and decides whether it becomes a card. A third finding on the same class of defect, or one more case on a quantifier that has no domain, is not a reason for another round; it returns to the owner as the class decision above.
- **Say what you cannot judge.** A reviewer who lacks the knowledge of the domain (for example payments, law or a regulated process) does not turn that gap into findings. It states the limit in the summary, names the criterion it could not check and the person who can, and judges the rest. A limit is a note and a question to the owner, never a blocking finding and never an approval of the part it did not check.

## Convergence of an examination

The same closed-criteria idea holds for the source-blind examiner, with the words it already has.

- **The basis of an unmet verdict is its class.** An unmet verdict gives exactly one class: `oracle_gap`, `product_violation`, `expectation_defect` or `observation_gap`. A point that fits none of them is a note, not an unmet verdict. The examiner judges the fixed expectations only; it adds no row and no requirement.
- **The level is the round limit.** `quick` admits one examination, `standard` two and `extended` three. A repair round fixes the unmet rows of its class and the next examination judges those rows again; a new instance of a class already named is the same finding, still open.
- **The owner decides what is good enough.** An unmet row of any class but `observation_gap` makes the examination rejected: it is repaired (the product, the oracle or the expectation), never waived. An unmet `observation_gap` row leaves the examination indeterminate until the owner observes it again or waives it, and only the owner waives it: `nwdes expectations open --from-current`, `nwdes expectations waiver add` with its author and reason, then `nwdes expectations close --revise`. While examinations are left, the waiver counts in the next examination (the verdict keeps a copy taken when that examination closes). At the last allowed examination there is no next one: the same waivers accept the examination itself, no examination is counted, the examiner's closed verdict is not rewritten, and a waiver for any row that is not an unmet `observation_gap` is refused.

## Design-review question set

Structure (algebra) and time (protocol) questions that make a design review
adversarial instead of confirmatory. Finds structural incoherence, never
temporal holes -- a temporal gap needs the model checker (T5), not this list.

**Structure (algebra):**

- **S1** [INSPECTIVE] -- for every finite sum type, list the cases and pair
  each with its domain meaning; flag any case with no meaning and any
  meaning split across cases.
- **S2** [MECHANICAL] -- for every pair of invariants mentioning the same
  field, construct a state satisfying the first and check the second,
  delegated to a property test; "I couldn't find one" is not evidence.
- **S3** [MECHANICAL] -- for every invariant proven under an added
  hypothesis, remove the hypothesis and verify a counterexample still
  exists; if none exists the hypothesis was decorative, and the
  conditional theorem was the signal a type was needed.
- **S4** [INSPECTIVE] -- every unreachable arm of a total function must be
  made unreachable by the type, never by a comment.

**Time (protocol):**

- **T5** [MECHANICAL] -- declared progress/liveness: show do-nothing;
  model-check liveness excludes it; safety-only: `NOT_APPLICABLE`.
- **T6** [INSPECTIVE] -- name every fairness assumption's real guarantor,
  monitor, and violation consequence.
- **T7** [JUDGEMENT] -- list every model step and name the real code
  mechanism guaranteeing its atomicity; the answer must be a code
  reference, never prose. If it cannot be named, the review returns the
  QUESTION to the human, not a verdict.

**Marking rule (three values, load-bearing):** MECHANICAL = a tool answers,
the outcome is a fact -- if the tool was not executed, the review is
INCOMPLETE BY CONSTRUCTION, never approvable. INSPECTIVE = no tool, but the
answer is a fact readable on the artifact. JUDGEMENT = the answer is a
question returned to the human, never a verdict.
