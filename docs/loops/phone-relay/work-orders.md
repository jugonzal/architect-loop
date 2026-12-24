---
needs: [order-contract, phone-relay/D1, phone-relay/D3, phone-relay/D8, command-center/D17]
touches: [plugin/skills/loop-relay/references/work.md, plugin/skills/loop-relay/scripts/pick.py, plugin/skills/loop-design/SKILL.md, tests/test_relay_pick.py]
effects: [a plugin release that has this skill cut and installed on the owner's desktop for the proofs (the owner cuts it; gates: release)]
ships-to: main
---
# Work queued on the phone runs on the desktop

## Done when

- **C1** A queued build runs `/loop-build` in its own worktree and ends with an open pull request, linked from the
  order. The owner's own checkout, with its uncommitted files, is unchanged. Prove: one build queued from a
  phone, of a `sandbox` concern or of another project of the owner's left unnamed (per D4), with `git status` of the
  main checkout before and after, from main.
- **C2** Queued proofs, records, ship briefs and designs run their skills, and each result can be read on the page. A
  design's open questions come back as cards, and it decides none of them for the owner (per D3). Prove: one order of
  each, on this repository or on such a project (per D4), from main.
- **C3** A check runs every queued answer, record, proof, ship brief and design, then starts at most 3 builds (per D1,
  D3). The other builds stay queued and say so. Prove: tests of the pick on mixed queues, by CI on main.

## Design

### Approach

- `pick.py` sorts the queue: answers first, since they can unblock the rest, then records, proofs, ship briefs and
  designs, one after another. Then at most 3 builds (per D1), each in its own worktree with its own agent, as
  `/loop-build <loop> --ready` does.
- After the answers, the status is derived again, so an order they made out of date is refused, not run.
- **It builds on `claim.py` and `answers.md` as merged** (per D2): taking, finishing and interrupting an order work the
  same for every kind, so nothing here takes an order in another way.
- **A design with nobody there** (per D3): `loop-design` gains a section for a design order from the page. It reads the
  code and shapes the design as usual, but writes every question to its file with its options instead of asking it, and
  records no decision. The next published status makes each question a card. It merges its loop-document PR under
  `LOOP.md` §2.1.
- A run that reaches a gate stops that order and says which gate and why. Approving it from the phone is
  `gated-orders`' work, and this concern does not wait for it.
- The result on the page is the skill's final report and any pull request's link.

Rollback: revert the PR. Open pull requests stay for the owner to close.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |
| D1 | One check runs all queued answers, records, proofs and ship briefs, then at most 3 builds. | Juan, 2026-12-22 | |
| D2 | This concern relies on the merged code of `answer-orders`, not on its proofs, so its `needs` no longer names that concern. If a later proof finds a fault in how orders are taken, this work may need a fix too. | Juan, 2026-12-23 | Rejected: waiting for `answer-orders`' claims, which need orders queued from a phone and a scheduled check |
| D3 | A design order runs in a check with nobody there. It drafts the design and writes each question to the page as a card, and decides nothing for the owner. | Juan, 2026-12-23 | Adds `loop-design`'s skill to `touches`. Rejected: leaving a design order queued until the owner is at the desktop |
| D4 | Scheduled checks on another project of the owner's count as proof of this concern, on the terms of `answer-orders` D1: the evidence line leaves out the project's name, pull requests, commits and content, and says that it cannot be checked from this repository. | Juan, 2026-12-23 | |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
