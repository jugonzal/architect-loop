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

## Shipped
