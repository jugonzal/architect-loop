---
needs: [order-contract]
touches: [plugin/skills/loop-relay/templates/relay.html, tests/test_relay_page.py]
effects: []
ships-to: main
---
# The owner decides from one page on the phone

## Done when

- **C1** In the Claude app on Android and on iPhone, the owner can read each question with its options and
  recommendation, choose one, add a note and queue it, and can cancel an order that no run has taken. Prove: a
  walkthrough on each, with the stored orders read back, on the page from main.
- **C2** The page shows when the desktop last checked in, each order's state and its result. It says so when the
  status is old or storage cannot be reached. Prove: the page opened against stored fixtures for each case, from
  main.
- **C3** Text from the repository and from pull requests is shown as text and never runs, and only the page's owner
  can read or write its storage. The page links to a pull request for a merge and offers no merge or deploy. Prove:
  tests of the template with hostile fixtures, by CI on main, and the page's declared storage rules read back.

## Design

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
