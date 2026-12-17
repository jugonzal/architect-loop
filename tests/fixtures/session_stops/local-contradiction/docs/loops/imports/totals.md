---
needs: []
touches: [src/totals/]
effects: []
ships-to: staging
---
# An import ends with its totals

## Done when

- **C1** The totals count the rows read. Prove: 1 sheet, on staging.
- **C2** The totals name the sheet. Prove: 1 sheet, on staging.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |
| D1 | The totals are plain text. | Ana, 2026-12-03 | |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

- 2026-12-11 · C1 · CONTRADICTS · rung 3 · staging @3333333 · the totals come out as HTML, which contradicts D1
- 2026-12-11 · C2 · CONTRADICTS · rung 3 · staging @3333333 · a refund is billed twice, which contradicts billing/D1

## Shipped
