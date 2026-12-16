---
needs: [status-reads-loop-branch]
touches: [services/status/status/facts.py, services/status/status/repository.py, services/status/tests/test_loop_branches.py]
effects: [staging/status redeployed so that it serves this concern (the owner deploys it; gates: deploy)]
ships-to: staging
---
# The status service sees what is on a loop's branch

## Done when

- **C1** The status service gathers the facts of each `loop/<loop>` branch (its commits and trailers, and the PRs
  based on it) and derives the same states as the terminal for the same facts, `integrated` included. Prove: the
  parity test plus a new test with a long-session fixture loop, in CI on main.
- **C2** On staging, the status service shows a concern of a real long-session loop as `integrated` while its work
  is on the loop branch only. Prove: read `/loops/<loop>` from staging/status during G2's run, on staging.

## Design

### Where we are

### Options

### Approach

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
