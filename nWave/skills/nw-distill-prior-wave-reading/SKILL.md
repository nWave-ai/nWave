---
name: nw-distill-prior-wave-reading
description: "Reads and reconciles durable product, architecture, and platform authorities before DISTILL compiles an executable oracle."
user-invocable: false
disable-model-invocation: true
---

# DISTILL Prior-Authority Reconciliation

Run before authoring or binding an acceptance oracle.

1. Start from the supplied block. It is the canonical handoff's projection for
   your one slice, and it is your input and authority for that slice. Its items
   that carry their text are complete: use them as the semantic input of the
   oracle, and do not reopen a file for their text.
2. Open a named product or architecture file (value seed, vision, job, journey,
   KPI, brief or ADR) only for a semantic decision the block does not state, and
   only for that decision. For a multi-value feature, the common authority and
   the local slice delta are the files that may state it. If neither the block
   nor the file states the decision, ask its owner and never write the authority
   yourself.
3. Read platform/environment authorities only when the delivery has an
   operational obligation.
4. Reconcile contradictions by their durable owner. A contradiction blocks and is
   returned to the durable authority that owns the fact; do not write an
   upstream-issues file or copy the dispute into a second document.
5. Missing design required for an executable oracle blocks with WHAT/WHY/HOW.
   A genuinely unaffected optional lens is `NOT_APPLICABLE`, not a fabricated
   section.
6. Record semantic decisions only in their durable authority. No wave log,
   handover, delta or progress ledger.

The output is the minimum verified semantic input needed by `nw-distill`:
product intent, durable design decisions, oracle choice, boundaries,
obligations and applicability. Software derives execution details.
