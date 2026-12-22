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
- **C3** A check runs every queued answer, record, proof and ship brief, then starts at most 3 builds (per D1). The
  other builds stay queued and say so. Prove: tests of the pick on mixed queues, by CI on main.

## Design

### Approach

- `pick.py` sorts the queue: answers first, since they can unblock the rest, then records, proofs and ship briefs,
  one after another. Then at most 3 builds (per D1), each in its own worktree with its own agent, as
  `/loop-build <loop> --ready` does.
- After the answers, the status is derived again, so an order they made out of date is refused, not run.
- A run that reaches a gate stops that order and says which gate and why. Approving it from the phone is
  `gated-orders`' work, and this concern does not wait for it.
- The result on the page is the skill's final report and any pull request's link.

Rollback: revert the PR. Open pull requests stay for the owner to close.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |
| D1 | One check runs all queued answers, records, proofs and ship briefs, then at most 3 builds. | Juan, 2026-12-22 | |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
