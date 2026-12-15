---
description: Routes an actual artifact or candidate diff to the matching independent reviewer.
argument-hint: '[owner] [repository-relative artifact or diff identity]'
---

# NW-REVIEW

Load `~/.claude/skills/nw-review/SKILL.md`. Review the actual artifact and cite
evidence, using the exact installed reviewer role per `nw-role-invocation`;
never substitute a producer summary or retired delivery narrative.

Inside a nwdes or nwexpress delivery, look for the bundle (`nwdes prompt`) or packet (`nwexpress packet`) the delivery gave you
and record the verdict with its commands; a chat report is not a record. Outside a delivery, answer in chat.
