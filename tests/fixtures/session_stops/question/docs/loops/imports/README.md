---
mode: long-session
---
# A customer imports a spreadsheet

Open questions: one in this README blocks storage, one in parser's file blocks its C1. One blocks nothing, and one
blocks a parked concern; neither stops the session.

## Goals

- **G1** A customer imports a sheet of past reports.

## Shared decisions

| # | Decision | Decided by, date | Notes |
| --- | --- | --- | --- |
| D1 | Sheets are read as CSV. | Ana, 2026-12-01 | |
| D2 | An import keeps every row. | Ana, 2026-12-01 | |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |
| Q1 | Store rows in one table or one per sheet? | storage | One table |
| Q2 | Should a later loop import from email? | | No |
| Q3 | Which format do exports use? | exports | CSV |

## Evidence

## Shipped
