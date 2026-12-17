---
needs: [parser]
touches: [src/imports/storage/]
effects: []
ships-to: staging
---
# Each imported row is stored as a past report

Row: ready, through a need in the same long-session loop that is integrated (long-session/D4): parser's work is on
`loop/imports` with an independent HOLDS, not on main.

## Done when

- **C1** Every parsed row is stored once. Prove: an import, on staging.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
