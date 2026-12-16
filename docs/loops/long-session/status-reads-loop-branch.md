---
needs: [integrated-state, command-center/D50]
touches: [plugin/skills/loop-status/SKILL.md, plugin/skills/loop-status/scripts/loop_status.py, tests/test_loop_status.py, tests/fixtures/loop_status/]
effects: [a plugin release so that terminals and agents derive the new state (the owner releases it; gates: release)]
ships-to: main
---
# loop-status derives a long-session loop's state from its loop branch

## Done when

- **C1** In a loop with `mode: long-session`, a concern whose PR merged into `loop/<loop>` with an independent
  HOLDS in its body, and none of whose work is on `main`, derives as `integrated`. A dependent concern in the same
  loop is `ready`, not `blocked`, once every need of it is `integrated` or met as command-center/D50 says (per D4).
  A loop without the mode derives exactly as before (G3). Prove: fixture tests in CI on main, with a need merged
  into the loop branch with a HOLDS, one merged without, one only on its own branch, and the same facts in a loop
  without the mode.
- **C2** When staging serves the head of `loop/<loop>`, the board reads it as that loop's integration run, not as
  drift, and names any other loop branch staging serves as a finding (per D9). Prove: fixture tests with a served
  commit on a loop branch, one on another loop's branch, and one on no branch, in CI on main.
- **C3** For a loop whose branch is on `main` by a merge commit, the board lists each claim the Integration
  section covers that has no staging HOLDS, and each claim no check covers, as a named gap for the owner (per
  D10, D12). Prove: fixture tests with a covered claim holding, a covered claim unproven and an uncovered claim, in
  CI on main.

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
