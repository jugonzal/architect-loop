---
needs: [order-contract, live-board/quiet-loops-offered, live-board/D1, live-board/D3, phone-relay/D3]
touches: [plugin/skills/loop-relay/scripts/orders.py, plugin/skills/loop-relay/scripts/relay.schema.json, plugin/skills/loop-relay/scripts/pick.py, plugin/skills/loop-relay/templates/relay.html, plugin/skills/loop-relay/references/answers.md, plugin/skills/loop-relay/references/work.md, plugin/skills/loop-design/SKILL.md, tests/test_relay_orders.py, tests/test_relay_pick.py, tests/test_relay_page.py, tests/fixtures/relay/]
effects: [a plugin release that has this skill cut and installed on the owner's desktop for the proof of C3 (the owner cuts it; gates: release)]
ships-to: main
---
# The owner parks or keeps a quiet loop from the phone

## Done when

- **C1** The page shows one card for each quiet loop, with what parking would hide, and Park and Keep as its only
  answers. It shows the unproven claims when the loop's work is all live. Prove: page tests, by CI on main.
- **C2** Only `orders.py` turns the answer into a command. An order for a loop that is no longer quiet, or that names
  anything but park or keep, does not run and says why. Prove: tests of each case, by CI on main.
- **C3** One Park queued on the phone is recorded and merged by a scheduled check with nobody at the desktop, and the
  loop's cards leave the page. Prove: one real order, from main. It may be on another project of the owner's, left
  unnamed (as `published-status` D1 allows).

## Design

### Where we are

- Verified (`relay.schema.json` on main @28aafb1): the kinds of order are answer, design, build, prove, record and
  ship brief. None can park a loop.
- Verified (`publish.py` on main): it stores each loop's document whole, so the new `quiet` field reaches the page with
  no change there.
- Verified (`pick.py` on main @23cc6f2, 2026-12-25): it orders the queue by its own list of kinds, and a kind that is
  not in it stops the script. So the new kind is added there too, before `answer`: an answer moves its loop, which would
  make a Park or a Keep queued with it out of date.

### Approach

- **A new kind of order, `quiet`**, whose target is a loop and whose choice is `park` or `keep`. It becomes
  `/loop-design <loop> park` or `keep`, which `live-board/quiet-loops-offered` defines. The check takes it with the
  answers, first, because it is the owner's decision (per D3) and writes only loop documents.
- **It crosses no gate.** Parking hides a contradiction from the board, and the card names each one before the owner
  answers.
- **The cards have a section of their own**, above the questions, with the loops that hold the most cards first. The
  loop filter applies to them as to every other section.
- A desktop with an older release does not run a kind of order it does not know, so the page and the release must match. The
  page's template is updated after the release is installed.

Rollback: revert the PR and release, then publish the earlier template again. Loops already parked stay parked.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |
| D1 | This concern does not wait for the proofs of `relay-page`, `loop-filter` and `quiet-checks`. It builds on their code, which is on main. Their missing proofs stay on the board. | Juan, 2026-12-25 | |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
