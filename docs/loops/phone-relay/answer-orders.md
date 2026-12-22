---
needs: [order-contract, phone-relay/D1, command-center/D17]
touches: [plugin/skills/loop-relay/references/answers.md, plugin/skills/loop-relay/scripts/claim.py, plugin/skills/loop-design/SKILL.md, tests/test_relay_claim.py]
effects: [a plugin release that has this skill cut and installed on the owner's desktop for the proofs (the owner cuts it; gates: release)]
ships-to: main
---
# An answer given on the phone becomes a recorded decision with nobody at the desktop

## Done when

- **C1** A scheduled run turns a queued answer into a numbered decision in the right file, in the owner's words,
  through `/loop-design`, and merges its loop-document PR under `LOOP.md` §2.1. Prove: one answer to a `sandbox`
  question queued from a phone, with the run and the merged PR listed, from main.
- **C2** An order runs at most once. Two runs that overlap never both run it, and an order whose run died is shown as
  interrupted, not run again silently. Prove: tests of each change of an order's state, by CI on main, then two runs
  started together on one order.
- **C3** An order that cannot finish says why on the page: a permission it lacked, a gate it reached, or a follow-up
  question, which becomes a new card. Prove: one order for each of the three, from main.

## Design

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |
| Q1 | Under which permission set-up does a scheduled run finish `/loop-design` with its commit, pull request and merge, with nobody attending? (a spike: try each) | C1, C3 | Auto mode, and whatever it refuses is reported on the page |

**Q1 options**
- **Auto mode as it is**: nothing to set up, but its safety check may stop a push or a merge. (recommended)
- **Auto mode with a short list of allowed commands**: fewer stops, but each person must review and add the list.
- **Prepare only, and merge by hand**: the fewest permissions, but every answer leaves a PR waiting for the owner.

## Evidence

## Shipped
