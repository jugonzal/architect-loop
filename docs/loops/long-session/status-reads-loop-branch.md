---
needs: [integrated-state, command-center/D50]
touches: [plugin/skills/loop-status/SKILL.md, plugin/skills/loop-status/scripts/loop_status.py, tests/test_loop_status.py, tests/fixtures/loop_status/]
effects: [a plugin release so that terminals and agents derive the new state (the owner releases it; gates: release)]
ships-to: main
---
# loop-status derives a long-session loop's state from its loop branch

## Done when

- **C1** In a loop with `mode: long-session`, a concern whose PR merged into `loop/<loop>` with an independent HOLDS
  in its body, and none of whose work is on `main`, derives as `integrated`. A dependent concern in the same loop
  is `ready`, not `blocked`, once every need of it is `integrated` or met as command-center/D50 says (per D4). The
  branch `loop/<loop>` and its graduation merge are never read as a concern's work. A loop without the mode derives
  exactly as before (G3). Prove: fixture tests in CI on main, with a need merged into the loop branch with an
  independent HOLDS, one merged without, one only on its own branch, and the same facts in a loop without the mode.
- **C2** When staging serves the head of `loop/<loop>`, the board reads it as that loop's integration run, not as
  drift, and names any other loop branch staging serves as a finding (per D9). Prove: fixture tests with a served
  commit on a loop branch, one on another loop's branch, and one on no branch, in CI on main.
- **C3** Once `loop/<loop>` is on `main`, the board lists each claim the Integration section covers that has no
  staging HOLDS, and each claim no check covers, as named gaps (per D10). It reports as drift a loop whose branch
  head is not an ancestor of `main` though its concerns' work is (per D12, D16). Prove: fixture tests with a covered
  claim holding, a covered claim unproven, an uncovered claim and a squash-merged branch, in CI on main.

## Design

### Where we are

- Verified (`loop_status.py` `pr_on_main`, `work_on_main`, `building`, main @4d18e94): a merged PR whose merge
  commit is not on `main` leaves its concern `building`; PR facts already carry `base`.
- Verified (`loop_status.py` `need_met`): a need is met only when its work is on `main`.
- Verified (`loop_status.py` line 107): first-parent merges link work by head branch, so `loop/<loop>` would read as
  concern `<loop>` of a loop named `loop` unless excluded.

### Approach

Per D4, D9, D10, D12, D15 and D16, and command-center/D50. Insert `integrated` above `building` in the row order,
keyed on the PR's `base` being `loop/<loop>`, its state merged, and the independent verdict in its body. In
`need_met`, a need in the same long-session loop is met by `integrated`. Read the Integration section by the
format `integrated-state` fixes. Git-only facts (PRs unreadable) leave the state `unknown`, which is true.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
