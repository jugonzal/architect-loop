---
needs: [integrated-state, status-reads-loop-branch]
touches: [plugin/skills/loop-status/scripts/loop_status.py, tests/test_session_stops.py, tests/fixtures/session_stops/]
effects: [a plugin release so that sessions read the verdict (the owner releases it; gates: release)]
ships-to: main
---
# loop-status tells a long session whether to keep going

## Done when

- **C1** For a loop in long-session mode, the status document's `session` verdict is `stop` when a question blocks
  any of its concerns that is not done, or when the latest verdict on a claim contradicts one of the loop's shared
  decisions, naming each reason, and `continue` otherwise (per D5, D14). Prove: fixture tests in CI on main, with
  an open question, a contradiction of a shared decision, a contradiction local to one concern (which does not
  stop the loop), and none.
- **C2** The verdict lists as parked each concern whose next step crosses a `LOOP.md` §2 gate, with its holder, and
  parking one never stops the session (per D5). Prove: fixture tests in CI on main, with a concern whose effect
  crosses `spending` beside two ready concerns.

## Design

### Where we are

- Verified (`loop_status.py` `question_blocks`, `queue`, main @4d18e94): status already knows which questions block
  which concerns and which items wait on a gate's holder, so the verdict is a reading of facts it has.

### Approach

Per D5, D14 and D15. Compute the verdict after every concern is derived, from the same question and gate data the
owner's queue uses, and write it on the loop in the status document. Needs `status-reads-loop-branch` because both
change `loop_status.py`.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
