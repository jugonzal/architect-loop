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

### Approach

- `publish.py` runs `loop_status.py --json`, then writes one file for the queue and the rest of the small parts, and
  one file for each loop. On this repository the four loops there were before this one took 225 KB. A loop over
  the limit is split by concern (C1).
- The run saves those files with the artifact tool that writes from files, so the text costs no tokens (C2). They go
  under the repository's git directory (`git rev-parse --git-path loop-relay`), so the checkout stays clean.
  Assumed: the tool accepts files there. Its description asks for the working directory and may refuse `/tmp`.
- A loop missing from the new status is deleted in a second write, since the tool that writes from files cannot
  delete.
- The check-in is written first, before the status is derived, so a run that fails later still shows (C3).
- If the status cannot be derived, the last one stays, and the check-in says why.

Rollback: revert the PR. Storage is a copy, and the next run rewrites it.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
