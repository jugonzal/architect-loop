---
needs: [integrated-state]
touches: [plugin/skills/loop-design/SKILL.md]
effects: [a plugin release so that sessions can write the suite (the owner releases it; gates: release)]
ships-to: main
---
# The owner approves a loop's integration suite before it runs

## Done when

- **C1** `/loop-design <loop>` sets `mode: long-session` on the owner's yes, recorded as a decision (per D1). Prove:
  the first real loop that opts in (per D14), with its README diff, on local.
- **C2** Once every concern is `integrated`, `/loop-design <loop> integration` drafts the Integration section from
  the code on `loop/<loop>` and the concerns' claims, lists the claims no check covers, and records the owner's
  approval as a decision before anything runs it (per D8, D10). Prove: the first real loop that opts in (per D14),
  with the section, its uncovered claims and the approving decision, on local.

## Design

### Where we are

- Verified (`plugin/skills/loop-design/SKILL.md`, main @4d18e94): design has no step for a suite, and no notion of
  a loop branch.

### Approach

Per D1, D8, D10 and D15. The suite is drafted against the code on `loop/<loop>`. Per D8 that code exists already,
so the draft names, for each check, the claim it would catch if that claim were false, which is how the owner
judges whether it fits what was built rather than what was meant.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
