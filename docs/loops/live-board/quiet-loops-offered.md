---
needs: [older-prs-read, live-board/D1, live-board/D2, live-board/D3]
touches: [plugin/skills/loop-status/scripts/loop_status.py, plugin/skills/loop-status/scripts/status.schema.json, plugin/skills/loop-status/SKILL.md, plugin/skills/loop-design/SKILL.md, docs/method.md, tests/test_loop_status.py, tests/test_status_schema.py, tests/fixtures/loop_status/, tests/fixtures/status/, app/src/api/status.gen.ts]
effects: [a plugin release that has these skills cut and installed on the owner's desktop for the proof of C3 (the owner cuts it; gates: release)]
ships-to: main
---
# The board asks the owner about each loop that has stopped moving

## Done when

- **C1** A loop is offered exactly when it has not moved for 28 days and is neither done nor parked. A loop with an
  open pull request is moving, and one whose dates cannot be read is never offered. Prove: tests of each case, by CI on
  main.
- **C2** Each offer says when the loop last moved, how many cards and agents' steps parking would hide, which
  contradictions it would hide, and which unfinished concerns elsewhere need it. When all its work is live, it says so
  and lists each unproven claim. Prove: tests against the fixtures, by CI on main.
- **C3** On the owner's Park, the decision and `parked` are recorded, and the loop's cards leave the board. On Keep,
  the decision is recorded and the offer is gone for 28 days. Prove: one of each on a real project, from main.

## Design

### Where we are

- Verified (`loop_status.py` on main @28aafb1): parking works, and nothing suggests it. The facts hold no dates for
  loop documents, commits or merges.
- Verified (the same): a blocked concern still offers the proof of what it needs when that is in a parked loop.
- Verified (`status.schema.json` and the app on main): a new kind of queue item must be added to every reader, the app
  included. An optional field on a loop, as `session` and `integration` are, needs only the app's generated types.
- Verified (`publish.py` on main): a relay check is quiet only while the status stays the same, so a count of days in it
  would end every quiet check.

### Approach

- **Movement** is the latest of: the last commit on main that changed `docs/loops/<loop>/`, the linked work's commits on
  main, and the heads of its branches. An open linked pull request means the loop is moving now. Evidence, decisions
  and design changes are all commits to the loop's documents, so D2's list needs nothing more.
- **Gathering adds those dates.** A caller that supplies facts without them, as the status service does, gets no offers.
  That is a known gap for the app.
- **The status document gains an optional `quiet` on a loop**: `since`, a date and never a count of days; `closing`,
  true when every concern that is not done or parked is shipped or stale; and the lists of C2. `schema_version` stays.
- **The board gets a section of its own, "Quiet loops (n)"**, above "Needs you", with the loops that hold the most
  cards first. Their cards stay below until the owner answers.
- **`/loop-design <loop> park` and `/loop-design <loop> keep`** record the answer. Park adds a shared decision and
  `parked: D<n>`. When closing out, the decision names each unproven claim it accepts. Keep adds only the decision, and
  its commit starts the 28 days again. Neither runs without the owner's yes, and both merge under `LOOP.md` §2.1.
- **Work that reaches main in a parked loop, after its parking decision, is a drift line**, so a loop that comes back to
  life is not hidden. Taking `parked` away is a new decision.
- A commit that changes many loops' documents at once restarts all their clocks. That delays an offer by 4 weeks at
  most, and is accepted.

Rollback: revert the PR and release. Loops already parked stay parked, by their decisions.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
