---
needs: [integrated-state]
touches: [plugin/skills/loop-build/SKILL.md, plugin/skills/loop-build/templates/, plugin/skills/loop-build/scripts/merge_main.sh, tests/test_merge_main.py]
effects: [a plugin release so that sessions can run the mode (the owner releases it; gates: release)]
ships-to: main
---
# A long session builds a loop's concerns until only a decision can unblock it

## Done when

- **C1** `/loop-build <loop> --long` builds every ready concern of a loop in long-session mode, one worktree each,
  with branches cut from `loop/<loop>` and PRs based on it (per D2). It merges each PR into `loop/<loop>` only once
  its body carries the independent verdict of D3, then reruns `/loop-status` and starts what became ready, and ends
  when the session verdict says `stop` or nothing is ready. Prove: the first real loop that opts in (per D14), with
  its transcript and the loop branch's history, on local.
- **C2** `scripts/merge_main.sh <loop>` merges `origin/main` into `loop/<loop>`, and on a conflict lists the
  conflicting paths and exits with one code when all are inside the loop's concerns' `touches` (the agent resolves
  them) and another when any is outside (the session stops for the owner), per D6. Prove: unit tests against a
  scratch repository, with a clean merge and conflicts inside and outside `touches`, in CI on main.

## Design

### Where we are

- Verified (`plugin/skills/loop-build/SKILL.md` steps 3, 10 and "Building in parallel", main @4d18e94): branches are
  cut from `origin/<main>`, the PR's base must be `<main>`, and the coordinating session merges nothing.

### Approach

Per D2, D3, D5, D6, D14 and D15. Add a "Long session" section beside "Building in parallel": the coordinator
creates `loop/<loop>` from `origin/main` if it is missing, runs `merge_main.sh` whenever `main` moves, builds each
ready concern in a worktree subagent, asks a fresh subagent for `/loop-prove`'s independent mode, merges under
the §2.1 row of D17, and loops on `/loop-status`'s session verdict. The PR-body template gains the independent
verdict lines in the format `integrated-state` fixes.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
