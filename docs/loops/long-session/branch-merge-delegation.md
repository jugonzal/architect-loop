---
needs: []
touches: [LOOP.md, plugin/skills/loop-init/templates/LOOP.md, plugin/skills/loop-init/SKILL.md]
effects: [a new LOOP.md §2.1 row that lets agents merge a concern PR into a loop branch (a change to the contract; the owner merges it; gates: merge), a plugin release so that new projects can adopt the row (the owner releases it; gates: release)]
ships-to: main
---
# Agents may merge an independently proven concern into its loop branch

## Done when

- **C1** `LOOP.md` §2.1 has a row that lets an agent merge a PR whose base is a `loop/*` branch when CI is green
  and its body carries the independent HOLDS and review of D3, and never a PR whose base is `main`, and §6 names
  the `loop/<loop>` branch and the merge commit of D12. Prove: read the merged `LOOP.md`, and `sh
  scripts/check.sh` green, in CI on main.
- **C2** `loop-init` offers the same row as an option when it writes or upgrades a project's `LOOP.md`. Prove: the
  template and the skill text, and `sh scripts/check.sh` green, in CI on main.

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
