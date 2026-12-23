---
needs: [order-contract, phone-relay/D6]
touches: [plugin/skills/loop-relay/templates/relay.html, tests/test_relay_page.py]
effects: []
ships-to: main
---
# The owner decides from one page on the phone

## Done when

- **C1** In the Claude app on Android (per D1), the owner can read each question with its options and
  recommendation, choose one, add a note and queue it, and can cancel an order that no run has taken. Prove: a
  walkthrough on a phone, with the stored orders read back, on the page from main.
- **C2** The page shows when the desktop last checked in, each order's state and its result. It says so when the
  status is old or storage cannot be reached. Prove: the page opened against stored fixtures for each case, from
  main.
- **C3** Text from the repository and from pull requests is shown as text and never runs, and only the page's owner
  can read or write its storage. The page links to a pull request for a merge and offers no merge or deploy. Prove:
  tests of the template with hostile fixtures, by CI on main, and the page's declared storage rules read back.

## Design

### Approach

- One HTML file with no build step, which declares the artifact's storage with reading and writing for the owner
  only (C3). It names no project: the name comes from the stored status.
- **Needs you** comes first: each card shows the question, what it blocks, its options and the recommendation, with
  none chosen for the owner. Then what can start now, then orders and their results.
- Orders are saved at once and can be cancelled until a run takes them (C1).
- If storage does not answer in 10 seconds, the page says so and keeps what was typed. A status older than a day is
  marked old (C2).
- Repository text is set as text, never as markup, and links open only `https://` addresses (C3).

Rollback: publish the previous template to the same page. Stored orders are kept.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |
| D1 | The page is done when it is proven in the Claude app on Android. Setup tells iPhone users that nobody has tried it there. | Juan, 2026-12-22 | |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

- 2026-12-22 · C1 · UNPROVEN · rung 1 · main @f1f7d05 · Half proven. On the page from main, holding this repository's real status, the owner queued a build from the Claude app on Android and cancelled it 7 s later. Read back, storage held one order (`queued`, never taken) and one cancel that names it. The owner reported that the page worked. No question was answered: no order of kind `answer`, with an option or a note, was stored. One walkthrough · needs owner: on the phone, choose an option on one question, add a note, queue it, then cancel it
- 2026-12-22 · C2 · HOLDS · rung 5 · main @f1f7d05 · The `check` workflow, run 51242845049 on f1f7d05, passed, and `tests/test_relay_page.py` gives 54 tests OK on the same tree. They run the page's own script against stored fixtures, in node with a stand-in for the browser and for storage: the last check-in and each outcome, each order state and its result, a status over a day old, storage that never answers (said within 10 s), storage that is absent and a listener that dies. Those failures were not provoked on the real page
- 2026-12-22 · C3 · HOLDS · rung 5 · main @f1f7d05 · The same run and tests cover markup, unsafe links and hidden characters in stored text, and that no control merges or deploys. On the owner's real page the storage rules read back as one rule for everything, read `owner` and write `owner`. Reads made as the lower roles `admin` (2 orders stored) and `interact` (6 status documents stored) returned nothing. A write as a lower role was not tried
- 2026-12-23 · C1 · HOLDS · rung 1 · main @f1f7d05 · On the page from main, in the Claude app on Android, the owner answered `gated-orders` Q1: storage held one order of kind `answer` with the option they chose and their note, saved while it was `queued`, and one cancel naming it, made 5 s later. The next check settled it as `cancelled` and it never ran. With the build queued and cancelled on 2026-12-22, that is two orders cancelled of two tried. The owner reported that the page worked. One person, one phone

## Shipped
