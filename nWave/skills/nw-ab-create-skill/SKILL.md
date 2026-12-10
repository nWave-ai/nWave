---
name: nw-ab-create-skill
description: "PROCEDURE — create one new skill. Use when a new SKILL.md must be written: checks overlap with existing skills, writes evaluations and a no-skill baseline first, then the minimal skill with a third-person what-and-when description, one-level references, and proof that it beats the baseline."
user-invocable: false
---

# nw-ab-create-skill (PROCEDURE)

**Kind**: PROCEDURE | **One job**: create one new skill | **One trigger**: a new skill is requested and no existing skill owns the job.

Source: Anthropic, *Skill authoring best practices* (platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices). Re-read it when a rule below is unclear.

## Deterministic step-sequence (run every time, in order)

1. **Overlap** — Search installed skills by name and description for the job. Reuse an owner before creating. Stop: an existing skill owns the job; route it to `nw-ab-optimize-skill` to be revised against the current builder standards. Extend it (steps 2-7 for the added content only) when the gap is missing content, not form.
2. **Gaps from real tasks** — Run 3 representative tasks WITHOUT the skill. Record each concrete failure or missing context. A gap Claude already handles is not content. Stop: no observed gap; no skill is needed.
3. **Evaluations first** — Write at least 3 evaluations before the skill: query, input files, expected behaviors (observable, checkable), plus 1 should-not-trigger query. Record the no-skill baseline result for each.
4. **Frontmatter** — `name`: lowercase, digits, hyphens, max 64 chars, no `anthropic`/`claude`, consistent with sibling names. `description`: third person, what it does AND when to use it, the key terms a request would contain, max 1024 chars, no XML. The description is the only text seen before selection; write it for discovery.
5. **Body, minimal** — Only what closes the recorded gaps; assume Claude knows the domain basics. Set freedom per task: heuristics for judgement work, exact template or script for fragile steps. One default per choice, not a menu. One term per concept. No dated facts outside an "old patterns" section. Concrete input/output examples where output quality depends on them. Multi-step work: a checklist the agent copies and ticks; quality-critical work: a check-fix-recheck loop.
6. **Progressive disclosure** — Body under 500 lines. Move detail to files linked directly from `SKILL.md` (one level deep, never chained); files over 100 lines start with a contents list. Deterministic operations go in scripts the skill runs, with explicit errors and justified constants. Forward-slash paths; descriptive file names.
7. **Prove** — Run the evaluations WITH the skill, from a fresh instance that loads it as a user would. Compare with the baseline. Check selection: it triggers on the evaluation queries and not on the should-not-trigger one. Iterate on observed misses only. Stop: no improvement over baseline; do not ship.
8. **Handoff** — Return: skill path, evaluations with baseline vs skill results, selection result, line count, open risks, `independent-review-needed`.

## Invariants

- Evaluations exist and ran before the skill is called done. Claimed quality without a with/without comparison is `INDETERMINATE`.
- No content without an observed gap; no new validator, hook, or command.
- Sources that are copyrighted: principles in own words, no verbatim passages unless the owner allows it.
- Test on every model the skill will run on; record which models were tested.

## Success criteria

- [ ] Overlap checked; no duplicate owner.
- [ ] 3+ evaluations and a should-not-trigger query written before the body; baseline recorded.
- [ ] Description: third person, what + when + key terms, within limits.
- [ ] Body under 500 lines; references one level deep.
- [ ] With-skill results beat the baseline; selection verified; models tested listed.
