---
needs: [status-reads-loop-branch]
touches: [services/status/tests/test_loop_branches.py]
effects: [staging/status redeployed so that it serves this concern (the owner deploys it; gates: deploy)]
ships-to: staging
---
# The status service sees what is on a loop's branch

## Done when

- **C1** For a long-session fixture loop, the status service derives the same states as the terminal,
  `integrated` included, from the facts it already gathers (per D18). Prove: a parity test with that fixture, in
  CI on main.
- **C2** On staging, the status service shows a concern of a real long-session loop as `integrated` while its work
  is on the loop branch only. Prove: read the loop from staging/status during G2's run, on staging.

## Design

### Where we are

- Verified (`services/status/status/facts.py` line 103, `services/status/tests/test_parity.py`, main @4d18e94): the
  service reads each PR's base and derives with the terminal's `loop_status.py`.

### Approach

Per D18. A test only. If it shows a fact the service does not gather, `/loop-design` widens `touches` to
`facts.py` or `repository.py`.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
