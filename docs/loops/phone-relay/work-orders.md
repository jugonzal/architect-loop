---
needs: [answer-orders]
touches: [plugin/skills/loop-relay/references/work.md, plugin/skills/loop-relay/scripts/pick.py, tests/test_relay_pick.py]
effects: [a plugin release that has this skill cut and installed on the owner's desktop for the proofs (the owner cuts it; gates: release)]
ships-to: main
---
# Work queued on the phone runs on the desktop

## Done when

- **C1** A queued build runs `/loop-build` in its own worktree and ends with an open pull request, linked from the
  order. The owner's own checkout, with its uncommitted files, is unchanged. Prove: one `sandbox` build queued from a
  phone, with `git status` of the main checkout before and after, from main.
- **C2** Queued proofs, records and ship briefs run their skills, and each result can be read on the page. Prove: one
  order of each, from main.
- **C3** A run takes answers before other work, and starts no more orders than its set limit. The rest stay queued and
  say so. Prove: tests of the pick on mixed queues, by CI on main.

## Design

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
