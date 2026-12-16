---
needs: []
touches: [LOOP.md, plugin/skills/loop-init/templates/LOOP.md, plugin/skills/loop-init/SKILL.md]
effects: [a new LOOP.md §2.1 row that lets agents write to loop branches (a change to the contract; the owner merges it; gates: merge), a plugin release so that new projects can adopt the row (the owner releases it; gates: release)]
ships-to: main
---
# Agents may write to a loop branch but never to main

## Done when

- **C1** `LOOP.md` §2.1 has one row (per D17) that lets an agent merge a PR whose base is a `loop/*` branch when CI
  is green and its body carries the independent verdict of D3, and merge `origin/main` into a `loop/*` branch with
  conflicts resolved only inside the loop's `touches`; never anything into `main`. §6 names `loop/<loop>` and the
  merge commit of D12, and §4's deploy quirk names the staging exception of D13. Prove: read the merged `LOOP.md`,
  and `sh scripts/check.sh` green, in CI on main.
- **C2** `loop-init` offers the same row as an option when it writes or upgrades a project's `LOOP.md`. Prove: the
  template and the skill text, and `sh scripts/check.sh` green, in CI on main.

## Design

### Where we are

- Verified (`LOOP.md` §2.1, main @4d18e94): the one delegated row covers only loop-document PRs into `main`.

### Approach

Per D3, D6, D12, D13 and D17. This concern owns every `LOOP.md` change of the loop, including the deploy text
that `deploy-loop-branch` makes true, so the two never share a path.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
