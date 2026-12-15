---
description: "Generates 3-5 divergent design directions through JTBD analysis, competitive research, structured brainstorming, and taste evaluation before convergence."
argument-hint: "[feature-id] - Optional: --work-type=[new-product|brownfield|pivot]"
---

# NW-DIVERGER: Structured Divergent Thinking Before Convergence

**Wave**: DIVERGE (between DISCOVER and DISCUSS, optional) | **Agent**: Flux (nw-diverger) | **Command**: `/nw-diverger`

## Overview

Execute DIVERGE wave through Flux's 4-phase workflow: JTBD analysis|competitive research|structured brainstorming|taste-filtered evaluation. Transforms a validated problem into 3-5 concrete, taste-scored design directions so DISCUSS can converge on one with confidence.

DIVERGE is optional. Brownfield features with a clear direction may skip it (see skip checklist in design spec). New products and pivot decisions benefit most from structured divergence.

## Delivery route

Use nwdes for delivery: read `nw-nwdes`. Divergent directions remain proposals
until a product choice is made; no candidate direction creates a delivery plan.
For DISCUSS, the host creates or selects the nwdes feature and builds the
installed Product Owner's prompt with `nwdes prompt`. The PO uses Bash and
`nwdes product decision add` to record the chosen direction and
unresolved alternatives, then closes. Render its brief with `nwdes document`.
The host orchestrates; a candidate-options report is not a second handoff.

## Interactive Decision Points

### Decision 1: Work Type
**Question**: What type of work is this?
**Options**:
1. New product -- no prior solution exists, full divergence needed
2. Brownfield feature -- existing product, exploring approach alternatives
3. Pivot / redesign -- existing feature being reconsidered from scratch
4. Other -- user provides custom context

### Decision 2: Research Depth
**Question**: How deep should competitive research go?
**Options**:
1. Lightweight -- 3 competitors, known market
2. Comprehensive -- 5+ competitors including non-obvious alternatives
3. Deep-dive -- cross-category research, adjacent markets, academic references

## Prior Wave Consultation

Before beginning DIVERGE work, read SSOT and prior wave artifacts:

1. **SSOT** (if the product documents exist):
   - the product `jobs.yaml` (`nwdes document read --kind product --name jobs.yaml`) -- validated jobs and opportunity scores
   - the product `vision.md` (`nwdes document read --kind product --name vision.md`) -- product vision and strategic context, including any DISCOVER assumptions already promoted here
2. **Project context**: `nwdes document read --kind project-brief --name project-brief.md` | `nwdes document read --kind stakeholders --name stakeholders.yaml` (if available)
3. **DISCOVER evidence** (if a DISCOVER pass ran for this problem): re-read the returned problem-validation evidence, or ask the user for it if not still in context -- customer evidence grounding the problem. Validated assumptions already live in the SSOT above.

If the product documents do not exist, this is the first wave using the SSOT model. DIVERGE will create them (hand over `jobs.yaml` with the validated job with `nwdes document write --kind product --name jobs.yaml --body-file PATH`).

**READING ENFORCEMENT**: You MUST read every file listed in Prior Wave Consultation above using the Read tool before proceeding. After reading, output a confirmation checklist. Do NOT skip files that exist -- skipping causes options disconnected from evidence.

## Agent Invocation

**Request words** (host, before invoking): hand over `diverge-request.md` with `nwdes document write --kind feature --feature {feature-id} --name diverge-request.md --body-file PATH` as the Dispatch section of `nw-diverge` specifies (read it for the block labels and source rule). Flux and Prism only read it; if it is missing, Flux returns NEEDS_INPUT asking for it.

@nw-diverger

Execute \*diverge for {feature-id}.

**Context Files:** see Prior Wave Consultation above + project context files.

**Configuration:**
- work_type: {Decision 1}
- research_depth: {Decision 2}

**SKILL_LOADING**: Before starting work, load your skill files using the Read tool from `~/.claude/skills/nw-{skill-name}/SKILL.md`. Skills encode your methodology -- without them you operate with generic knowledge only.

**Phase 1 -- JTBD Analysis:**
Flux reads `~/.claude/skills/nw-jtbd-analysis/SKILL.md`. Extracts and elevates the job from the raw request or DISCOVER evidence. Produces job statements (functional + emotional + social) and ODI outcome statements. Gate G1 validates job level and ODI minimum.

**Phase 2 -- Competitive Research:**
Flux invokes `nw-researcher` sub-agent for evidence-grounded competitive research. Maps how existing products serve the validated job. Identifies non-obvious alternatives. Gate G2 validates real products named and evidence quality.

**Phase 3 -- Brainstorming:**
Flux reads `~/.claude/skills/nw-brainstorming/SKILL.md`. Frames HMW question, applies SCAMPER lenses, states a probability per candidate, keeps tail candidates, and names options per `nw-requester-words`. Gate G3 validates diversity (mechanism|assumption|cost differ) plus the head-clustering read of the stated probabilities restated as one distribution over the curated six.

**Phase 4 -- Taste Evaluation:**
Flux reads `~/.claude/skills/nw-taste-evaluation/SKILL.md`. Applies DVF filter, scores surviving options on 4 taste criteria with locked weights, produces weighted ranking and recommendation with dissenting case. Gate G4 validates completeness and traceability.

**Peer Review:**
After Phase 4 gates pass, Flux invokes `nw-diverger-reviewer` (Prism) to validate all 5 dimensions, reading `diverge-request.md` itself. Max 2 revision iterations before handoff. Relay the reviewed `## For the requester` section of diverge-recommendation.md to the requester as written, `[new]` markers included.


## Success Criteria

- [ ] Job extracted at strategic or physical level (not tactical, not a feature description)
- [ ] Minimum 3 ODI outcome statements produced
- [ ] 3+ real competitors researched, at least one non-obvious alternative
- [ ] 6 structurally diverse options generated (different mechanism, assumption, cost; two tail candidates among the six or one differing in mechanism from every head candidate; head-clustering read documented; name_origin marked per option, every user-words name equal to its quoted span per `nw-requester-words`)
- [ ] All surviving options scored on all 4 taste criteria with locked weights
- [ ] Recommendation traceable to scoring matrix (no "feels right" overrides)
- [ ] Dissenting case documented for second-place option
- [ ] diverge-recommendation.md carries the `## For the requester` section, reviewed before relay
- [ ] Peer review approved by nw-diverger-reviewer
- [ ] Handoff accepted by nw-product-owner (DISCUSS wave)

## Next Wave

**Handoff To**: nw-product-owner (DISCUSS wave)
**Deliverables**: The candidate directions are ephemeral working material; only
the recommended direction and its explicit decision statement are returned
directly to DISCUSS, backed by the updated product `jobs.yaml`.

## SSOT Update

The durable product-level SSOT is the only normative handoff the next wave
reads -- not a per-wave decision file. Update it directly:

1. **Jobs SSOT**: hand over the product `jobs.yaml` with the validated job from Phase 1 with `nwdes document write --kind product --name jobs.yaml --body-file PATH`. Add changelog entry referencing this feature-id.
2. If the product documents do not exist, this is the SSOT bootstrap.

SSOT files use `schema_version` and `changelog` fields. The public schema walkthrough is `docs/guides/migrating-to-ssot-model/`.

## Expected Outputs

### SSOT updates (in the product documents)
```
  jobs.yaml                     (created or updated with validated job + changelog entry)
```

## Examples

### Example 1: New product divergence
```
/nw-diverger notification-system
```
DISCOVER evidence present for a validated problem. Flux re-reads the returned problem-validation evidence, extracts job ("minimize likelihood of developers missing critical failure signals"), researches 5 notification tools including non-obvious alternatives (ambient light signals, IDE annotations), generates 6 structurally diverse options, scores with taste evaluation, recommends proactive push with Slack integration. Updates `jobs.yaml` with validated job.

### Example 2: Brownfield feature without DISCOVER
```
/nw-diverger rate-limiting
```
No DISCOVER artifacts. The host writes `diverge-request.md` from the conversation and project-brief.md (`requester-verbatim` only for text the requester wrote; anything else `host-summary`); Flux works from that. Extracts job via 5 Whys from "we need rate limiting" to strategic level. Creates the product `jobs.yaml` (SSOT bootstrap). Proceeds through all 4 phases.

### Example 3: Skip validation (DIVERGE not needed)
```
/nw-diverger --skip auth-bugfix
```
Skip checklist evaluated: clear direction exists (bugfix), no competing approaches, self-evident path. DIVERGE skipped. User directed to `/nw-discuss` or `/nw-distill` depending on work type.
