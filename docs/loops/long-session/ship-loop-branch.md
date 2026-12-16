---
needs: [integrated-state]
touches: [plugin/skills/loop-ship/SKILL.md]
effects: [a plugin release so that sessions can brief a loop branch (the owner releases it; gates: release)]
ships-to: main
---
# The owner graduates a loop branch from one brief

## Done when

- **C1** `/loop-ship staging <loop>` writes a brief for the head of `loop/<loop>`: its concerns, their independent
  proofs, the approved suite, the declared effects, and the one deploy command, and stops for the owner (per D9).
  It refuses while staging serves another loop branch. Prove: a brief for a fixture loop branch, and a refusal
  while a second one is served, on local.
- **C2** After the deploy, when every check passes on the same served commit, the brief recommends the merge to
  `main` as a merge commit and nothing else; when any check fails it recommends no merge (per D11, D12). Prove:
  two local runs of the after-deploy step on fixture verdicts, one passing and one with a failed check, on local.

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
