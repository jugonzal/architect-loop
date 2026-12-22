---
needs: [order-contract]
touches: [plugin/skills/loop-relay/scripts/publish.py, plugin/skills/loop-relay/references/publish.md, tests/test_relay_publish.py]
effects: []
ships-to: main
---
# The page shows what the desktop last derived

## Done when

- **C1** The status is split into stored documents that each stay under 256 KiB, and joining them gives back the
  document `loop_status.py --json` printed. Prove: tests on this repository's own status and on one ten times its
  size, by CI on main.
- **C2** After a run, storage holds the queue, the loops and what agents can start, with the commit and time they
  were derived at. A loop that is gone from the repository is gone from storage. The status text never passes through
  the model. Prove: a run on the owner's desktop from main, with the stored documents read back and compared.
- **C3** Every run records when it checked in, also when it finds nothing to do. Prove: two scheduled runs with an
  empty queue, with their recorded times, from main.

## Design

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
