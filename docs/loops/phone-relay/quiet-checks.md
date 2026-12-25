---
needs: [order-contract, phone-relay/D7]
touches: [plugin/skills/loop-relay/SKILL.md, plugin/skills/loop-relay/scripts/publish.py, plugin/skills/loop-relay/references/publish.md, plugin/skills/loop-relay/scripts/relay.schema.json, plugin/skills/loop-relay/templates/relay.html, tests/test_relay_publish.py, tests/test_relay_page.py]
effects: [a plugin release that has this skill cut and installed on the owner's desktop for the proofs (the owner cuts it; gates: release)]
ships-to: main
---
# A check with nothing to do ends almost at once

## Done when

- **C1** A check is quiet only when no order waits or is being worked on, no other check is under way, and the status
  derived now is the one the page holds, but for its time. In every other case, and whenever that cannot be told, the
  check goes on in full (per D1). Prove: tests of each case, by CI on main.
- **C2** A quiet check stores its check-in and nothing else, and takes at most half the model turns that an empty check
  took before. Prove: two scheduled quiet checks, with their turns counted and the stored documents read back, from
  main. They may be checks on another project of the owner's, left unnamed (as `published-status` D1 allows).
- **C3** The page says when a quiet check last found the status unchanged, and does not call that status old. Prove:
  tests of the page after quiet checks more than a day after the last publish, by CI on main.

## Design

### Where we are

- Verified (the saved files of five scheduled checks on another project of the owner's, 2026-12-24 to 2026-12-25, so
  this cannot be checked from this repository): with no new commit on main and nothing queued, all five derived the
  same status, but for its time. Each stored all of it again.
- Verified (those five checks' transcripts): each took 11 to 15 model turns and 19 to 23 tool calls, and read 0.8 to 1.2
  million tokens, nearly all from the cache. Deriving the status took 64 to 80 seconds
  and no tokens.
- Verified (the scheduled task tool's description, read 2026-12-25): a task has no condition to test before it starts a
  session, and the orders can be read only with the owner's Claude account. So a check cannot be skipped from outside:
  the session starts, and can only end early.
- Verified (`publish.py` and `relay.html` on main @5eb97fb7): every check stores the whole status, and the page calls a
  status old a day after it was derived.

### Approach

- **The whole status is compared, not only the commits.** A pull request that opened, a check that turned red or a
  deploy changes what the owner should see without a commit on main. Deriving the status covers those and costs no
  tokens, so nothing is assumed (C1).
- **`publish.py quiet`** takes the saved lists of `runs`, `status` and `orders`. It derives the status, joins the stored
  parts and compares the two without their `as_of`. It uses `claim.py`'s own reading of the orders, so a dead run's
  order or one the owner took back is not quiet either. It prints `quiet: true` with the one write that checks in, or
  `quiet: false` with why.
- **`SKILL.md` runs it first**, and holds all that a quiet check needs, so no reference file is read for one.
- The check-in's `status_as_of` becomes the time of the status that was found the same. The page takes the later of
  that and the index's time to decide whether the status is old (C3). The format keeps its version: a page from before
  this ignores the field, and would only call an unchanged status old.
- **What is given up:** a check that dies before this step ends leaves no trace on the page but an older "Checked in".
  A check that goes on in full checks in first, as before.
- An order queued while the comparison runs waits for the next check, as one queued just after a check does.

Rollback: revert the PR and release. The next check stores everything again.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |
| D1 | A scheduled check looks first at whether anything has changed and whether anything is queued. If neither, it skips the rest. | Juan, 2026-12-25 | Asked for as "no new commits and nothing in the queue". The approach compares the whole status, which includes the commits |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
