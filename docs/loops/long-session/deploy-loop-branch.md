---
needs: [command-center/D86]
touches: [scripts/gcp/deploy.sh, docs/runbooks/deploy.md, tests/test_deploy_loop_branch.py]
effects: [the first deploy of a loop branch to staging (the owner runs it; gates: deploy), resuming staging from its pause (the owner runs it; gates: spending)]
ships-to: staging
---
# The owner can deploy a loop branch to staging with one command

## Done when

- **C1** `deploy.sh <service> staging <sha>` accepts the head of an `origin/loop/*` branch as well as a commit on
  `origin/main`, and `deploy.sh <service> production <sha>` still accepts only a commit on `origin/main` (per D9,
  D13). Prove: unit tests against a scratch repository with both branches, in CI on main.
- **C2** It refuses a staging deploy of a loop branch while the service serves a commit of another loop branch that
  is not on `main`, and names that branch (per D9). Prove: a unit test with a fake served commit, in CI on main.
- **C3** A deploy of a loop branch's head serves that commit. Prove: `sh scripts/gcp/served.sh` on each service's
  `/version` after the owner's deploy, on staging.

## Design

### Where we are

- Verified (`scripts/gcp/deploy.sh` line 62, main @4d18e94): it refuses any commit not an ancestor of
  `origin/main`, citing command-center/D32.
- Verified: no concern lists command-center/D32 in `needs`, so superseding it stales nothing (per D13).

### Approach

Per D9 and D13, and command-center/D86 once recorded. Keep the ancestor check for production, and for staging
also accept a commit equal to an `origin/loop/*` head. Its `LOOP.md` text is `branch-merge-delegation`'s.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
