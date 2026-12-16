---
needs: [integrated-state]
touches: [plugin/skills/loop-ship/SKILL.md]
effects: [a plugin release so that sessions can brief a loop branch (the owner releases it; gates: release)]
ships-to: main
---
# The owner graduates a loop branch from one brief

## Done when

- **C1** `/loop-ship staging <loop>` writes a brief for the head of `loop/<loop>`: its concerns, their independent
  verdicts, the approved suite, the declared effects, the one deploy command per service, and stops for the owner
  (per D9). Prove: the first real loop that opts in (per D14), on local.
- **C2** After the deploy and the suite's run, when every check passes on the same served commit, the brief
  recommends the merge to `main` as a merge commit, never a squash or rebase; when any check fails it recommends
  no merge (per D11, D12, D16). Prove: G2's run, on staging.

## Design

### Where we are

- Verified (`plugin/skills/loop-ship/SKILL.md` step 1, main @4d18e94): the brief lists work in `<served>..<candidate>`
  with the candidate usually `origin/main`, so a loop branch is a different candidate, not a new mechanism.

### Approach

Per D9, D11, D12 and D16. The candidate becomes the head of `loop/<loop>`, and the brief adds the suite, the
merge-commit instruction and the uncovered claims of D10.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
