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
| Q1 | Is a blank header row an error? | C1 | It is an error |

## Evidence

## Shipped
