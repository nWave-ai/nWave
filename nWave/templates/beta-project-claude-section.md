## nWave (beta) — How to Work in This Project

{{DELIVERY_ROUTE_FRAGMENT}}

| User wants... | Load / run |
|---|---|
| Validate a problem, compare directions, clarify jobs and journeys | `/nw-discover`, `/nw-diverge`, `/nw-discuss` |
| Architecture and reuse, operational constraints | `/nw-design`, `/nw-devops` |
| Public oracle, dispatch one Request | `/nw-distill`, `/nw-deliver` |
| Fix one observed defect | `/nw-bugfix` |
| Review an artifact or diff, reduce test noise | `/nw-review`, `/nw-optimize-tests` |
| Resume after an interruption | `git worktree list`; per lane `nwdes document read --kind feature --feature NAME --name handoff.json`; skill `nw-nwdes` |
| Parallel lanes, thin slices | `nw-swarm`, `nw-throughput`, `nw-product-value-slicing` |
| S/M/L evidence, splitting a Request | skill `nw-auto` |
| Anything else (methodology, routing, upgrade) | skill `nw-buddy` |

{{TOOL_BATCHING_FRAGMENT}}

{{QUESTION_FORMAT_FRAGMENT}}

{{DISK_POLICY_FRAGMENT}}

### Communication

<!-- GENERATED:communication-rules START — source of truth: nwave_ai.platform.config.NWaveConfig.effective_config() (ADR-CFG-001 Slice 2 -- ~/.nwave/config.json + .nwave/config.json); do not hand-edit (docgen renders this region) -->
- Communication verbosity: **standard**
<!-- GENERATED:communication-rules END -->

### Privacy — Non-Negotiable

nWave stores workflow data locally and collects no telemetry. Jev, a remote question service, is on by default for supported questions and sends only permitted data classes; switch it with `"jev": "authorized"` or `"jev": "unauthorized"` in `.nwave/config.json`. `TYPESAFE_API_KEY` is only Jev's technical prerequisite, not its authorization ([PRIVACY.md](../../PRIVACY.md)). Feedback via GitHub Issues is welcome, never required.
