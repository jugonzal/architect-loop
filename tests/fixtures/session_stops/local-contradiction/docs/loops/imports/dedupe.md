---
needs: []
touches: [src/dedupe/]
effects: []
ships-to: staging
---
# A row imported twice is stored once

## Done when

- **C1** A repeated row is dropped. Prove: 1 sheet with a repeated row, on staging.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |
| D1 | A repeated row is one that matches every column, so imports/D2 still holds. | Ana, 2026-12-06 | |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

- 2026-12-05 · C1 · CONTRADICTS · rung 3 · staging @4444444 · rows that differ only in case are dropped, which contradicts imports/D2

## Shipped
