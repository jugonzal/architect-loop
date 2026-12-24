---
needs: [relay-page, phone-relay/D6]
touches: [plugin/skills/loop-relay/templates/relay.html, tests/test_relay_page.py]
effects: []
ships-to: main
---
# The owner sees only the loop they are working on

## Done when

- **C1** Choosing a loop leaves only that loop's cards in Needs you and Can start now, and choosing all loops brings
  back every card. Orders always lists everything the owner queued (per D1, D2). Prove: tests of the page with cards
  of several loops, one that spans two loops and one that names none, by CI on main.
- **C2** The page opens on the loop last chosen, until the owner chooses another. A reload, a new status and a new
  version of the page keep it, also when that loop has no cards left (per D1). Prove: on a phone, choose a loop, close
  the Claude app, open the page again after a check has updated it, and see the same loop chosen, from main.
- **C3** The filter never hides anything silently. Each filtered section says how many cards the other loops hold and
  offers to show them all, and words typed on a hidden card are kept (per D3). Prove: tests of the counts, and of a
  typed note while its card is hidden, by CI on main.

## Design

### Where we are

- Verified (`plugin/skills/loop-relay/templates/relay.html` on main @dcce51bb, 2026-12-23): the page draws a card for
  every item of the status, with no way to choose. This repository's own status had 25 cards in Needs you, over 4
  loops, and 34 in Can start now (`loop_status.py --json` on main @ce124bce, 2026-12-23).
- Verified (`plugin/skills/loop-status/scripts/status.schema.json` on main @dcce51bb, 2026-12-23): the stored status
  already says where each card belongs. An item of the queue names its `loop`, which is null when it spans loops, and
  its `concerns`. A step that can start names its `concern`. Nothing the desktop writes has to change.
- Verified (the same page): `drawCards` forgets a card it is not given, and shows one that holds typed words as "no
  longer waiting for you". A filter that only passed fewer items would say that of a hidden card.
- Verified (the artifact tools' guide, read 2026-12-23): a page's `localStorage` survives a new version of the page,
  stays in one browser, and may be missing. The guide names a remembered filter as a use for it. The page keeps typed
  words there already.
- Assumed: the Claude app on Android keeps `localStorage` after it is closed. C2's proof checks it. If it does not,
  this concern goes back to design, to keep the choice in the artifact's storage instead.

### Approach

- **One native select above the sections**, labelled "Loop": all loops first, then each loop that has a card, by
  name, with its number of cards. The chosen loop stays in the list with 0 when it has none (C2).
- **A card belongs to a loop** when its `loop` is that loop or one of its `concerns` is in it, the rule
  `loop_status.py` uses to narrow its own board. An item that names no loop at all is always shown (C1).
- **Every card is still made and updated; the filter only decides which are placed on the page.** So a hidden card
  keeps its words, its choice and any save in progress, and is not taken for one that has gone (C3). A card that has
  gone but holds typed words is always shown, since its loop may not be known.
- **Under each filtered section's heading, one line** such as "19 more in 3 other loops", with a "Show all" button,
  which chooses all loops. A contradiction in another loop is only counted, like any other card (per D3). A section
  with nothing in the chosen loop says so and names the loop.
- The numbers beside Needs you and Can start in the page's navigation count the cards shown. Orders is not filtered,
  and keeps its own number (per D2).
- The choice is kept in `localStorage`, under a key of its own and by project, so each device remembers its own. If
  the browser keeps nothing, the choice lasts until the page is closed. All loops is the start for a new device.
- Loop names are untrusted text, as everything from storage is: they are set as text only (`relay-page` C3).

This changes the file `relay-page` was proven on, so `relay-page` turns stale when this merges, and its walkthrough on
a phone is done again with C2's.

Rollback: publish the previous template to the same page. The remembered choice is then ignored, and no order changes.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |
| D1 | The page filters by one loop at a time, or shows all loops. It remembers the last choice until the owner changes it. | Juan, 2026-12-23 | Rejected: several loops at once, which takes more taps to change; one concern within a loop, which adds a control and more ways to hide something needed |
| D2 | The filter covers Needs you and Can start now. Orders always lists everything the owner queued. | Juan, 2026-12-23 | Rejected: filtering Orders too, which could hide an order the owner is waiting on |
| D3 | For the loops it hides, the page shows only how many cards they hold, with a way to show all. A contradiction in a hidden loop is counted and not shown. | Juan, 2026-12-23 | Rejected: showing contradictions from every loop; saying nothing about hidden loops |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
