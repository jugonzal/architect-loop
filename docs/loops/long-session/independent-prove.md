---
needs: []
touches: [plugin/skills/loop-prove/SKILL.md]
effects: [a plugin release so that sessions can run the independent proof (the owner releases it; gates: release)]
ships-to: main
---
# A concern reaches its loop branch only on a proof its builder did not make

## Done when

- **C1** `loop-prove` has an independent mode for a concern PR based on `loop/<loop>`: a fresh agent that did not
  write the code reruns the PR's local proof, checks that each test fails without the change, reviews the diff,
  and writes its verdict and findings in the PR body, marked as independent (per D3). Prove: two local runs on a
  fixture PR, one whose test still passes without the change, which must not get a HOLDS, on local.
- **C2** `loop-prove` runs an approved Integration section on staging at the served head of `loop/<loop>`, gives a
  verdict per check, and after the owner's merge commit writes one staging evidence line per covered claim citing
  that commit (per D10, D12). Prove: G2's integration run, with its evidence PR, on staging.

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
