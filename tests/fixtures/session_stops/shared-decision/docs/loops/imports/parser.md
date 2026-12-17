---
needs: [D1]
touches: [src/parser/]
effects: [a release so that customers get the parser (the owner releases it; gates: release)]
ships-to: staging
---
# A sheet parses

## Done when

- **C1** A sheet parses. Prove: 3 sheets, on staging.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

- 2026-12-09 · C1 · HOLDS · rung 3 · staging @1111111 · 3 sheets parse
- 2026-12-10 · C1 · CONTRADICTS · rung 3 · staging @2222222 · a sheet of 20,000 rows loses every row past 10,000, which contradicts imports/D2

## Shipped
