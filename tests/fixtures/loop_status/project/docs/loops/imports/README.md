---
mode: long-session
---
# A customer imports a spreadsheet of past reports

**Intent.** A fixture loop in long-session mode (long-session/D1): its concerns are collected on `loop/imports`, and
one of them, parser, is merged there with an independent HOLDS in its pull request. It has no owner:, so anything
it queues waits on the owner LOOP.md §1 names, ana.

## Goals

- **G1** A spreadsheet of 1,000 past reports imports unchanged. Prove: an import, on staging.

## Shared decisions

| # | Decision | Decided by, date | Notes |
| --- | --- | --- | --- |
| D1 | Long-session mode: the loop's concerns merge into `loop/imports` after an independent proof. | Ana, 2026-12-16 | |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
