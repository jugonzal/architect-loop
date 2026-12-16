---
needs: [integrated-state]
touches: [plugin/skills/loop-design/SKILL.md]
effects: [a plugin release so that sessions can write the suite (the owner releases it; gates: release)]
ships-to: main
---
# The owner approves a loop's integration suite before it runs

## Done when

- **C1** `/loop-design <loop>` sets `mode: long-session` on the owner's yes, recorded as a decision (per D1).
  Prove: a local design session on a fixture loop, with the resulting README diff, on local.
- **C2** Once every concern is `integrated`, `/loop-design <loop> integration` drafts the Integration section from
  the code on `loop/<loop>` and the concerns' claims, lists the claims no check covers, and records the owner's
  approval as a decision before anything runs it (per D8, D10). Prove: a local design session on a fixture loop
  whose concerns are all integrated, with the section, its uncovered claims and the approving decision, on local.

## Design

### Where we are

### Options

### Approach

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
