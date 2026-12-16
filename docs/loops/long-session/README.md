---
owner: jugonzal
members: []
---
# A loop builds every concern it can on its own branch, and waits only for design and the merge to main

**Intent.** Today every concern waits three times: for the owner to review and merge its PR, for each concern in
its `needs` to be merged, deployed and proven, and for its own deploy and proof on staging, one concern at a time.
This loop adds an opt-in long-session mode. A loop collects its concerns on a branch of its own. An agent merges
each concern into that branch once a second agent has independently re-proven and reviewed it locally, and the
session goes straight on to whatever that merge made ready. The owner is interrupted only for design decisions.
The whole branch then goes to staging once, passes an integration suite, and reaches `main` through one merge by
the owner. Why now: the owner's review, `needs` chains and staging proofs are where concerns spend most of their
time waiting, and none of the three is what the owner most wants to spend attention on.

**Non-goals.**
- Changing anything for a loop that does not opt in (per D1). Its concerns are built, merged, shipped and proven
  as today.
- Deploying a loop branch to production, or any environment but staging (per D9).
- More than one loop branch on staging at a time (per D9).
- Running long-session mode on the hosted runner without the owner's spending yes (per D7).
- Proving each concern's claims on staging one by one. The integration suite replaces that for the claims it
  covers (per D10).
- An agent merging anything to `main`. That stays the owner's (per D12; `LOOP.md` §2).

## Goals

- **G1** In a loop in long-session mode, a session builds every concern that is ready, merges each into the loop
  branch after an independent local proof and review, and starts the concerns that merge made ready, with no
  action by the owner between them. It stops only for the conditions in D5. Prove: a local run on a fixture loop
  of at least three concerns, one of which needs another, that ends with all three on `loop/<loop>`, the
  dependent one started after its need merged, and no owner message in the transcript between the first build
  and the last merge, on local.
- **G2** A loop branch reaches `main` only through the owner's merge commit, after its integration suite passes
  on staging. Every claim the suite covers then has a staging HOLDS that cites a commit on `main`, and every claim
  it does not cover shows on the board as a named gap. Prove: one real loop graduated this way, with its suite's
  run, the merge commit, its evidence lines and the board, on staging.
- **G3** A loop that has not opted in derives every state exactly as before. Prove: the existing `loop-status`
  fixture tests and the status service's parity test pass unchanged, in CI on main.

## Relations

- **command-center**: relates. Several of its concerns list the same files: `plugin/skills/loop-status/` and its
  scripts (`status-derivation`, `needs-proven`, `owner-queue`, `status-people`, `addressed-to-people`,
  `merge-after-checks`), `plugin/skills/loop-{design,prove,ship}/SKILL.md` (`merge-after-checks`),
  `scripts/gcp/deploy.sh` (`service-schedules`) and `services/status/` (`status-service`, `app-served`,
  `status-callers`). None has an open pull request on 2026-12-15, so nothing collides today. A build here checks
  again before it starts, and this loop edits none of that loop's files.
- **command-center/D50**: needs a decision. D4 extends its rule for a `needs` inside a long-session loop and keeps
  it as written everywhere else, so `integrated-state` and `status-reads-loop-branch` rely on it.
- **command-center/D32**: contradicted by D9, which lets the owner deploy a loop branch's head to staging. See Q1.
  Nothing here edits command-center; the supersession is that loop's call.
- **command-center/D17**: needs a decision. Every skill change here is an ordinary concern, released by the owner,
  and the loop is driven with an installed release, never these working-tree skills.
- **sandbox**: relates. Its concerns are where a staging proof can dispatch safely. G1 is proven on a fixture loop
  instead, so this loop needs nothing from it.

## Where we are

- Verified (`scripts/gcp/deploy.sh` line 62, main @45f96d1): a deploy refuses any commit that is not an ancestor
  of `origin/main`, citing command-center/D32.
- Verified (`plugin/skills/loop-status/scripts/status.schema.json` line 78, main @45f96d1): the state enum has no
  state for work that is on a branch other than `main` but past review.
- Verified (`services/status/tests/test_parity.py`, main @45f96d1): the status service derives with the same
  `loop_status.py` as the terminal, so a new state there reaches the service through the script, but the facts
  the service gathers (`facts.py`, `repository.py`) cover `main` and pull requests only.
- Verified (`plugin/skills/loop-build/SKILL.md` step 3 and `LOOP.md` §6, main @45f96d1): a concern's branch is cut
  from `main` and its PR targets `main`. Proof before the merge lives in the PR body.
- Verified (command-center/D50): a need is met only when its work is on `main` with a HOLDS on some environment.
- Assumed: staging is paused on 2026-12-15 (the owner paused it on 2026-11-29), so G2's first run needs it
  resumed. Check with `gcloud sql instances list --project=loops-512401` before the first integration run.
- Missing: any record of how long concerns wait at each step. The bottleneck is the owner's report from
  2026-12-15, not a measurement.

## Shared decisions

| # | Decision | Decided by, date | Notes |
| --- | --- | --- | --- |
| D1 | Long-session mode is opt-in per loop, by `mode: long-session` in the loop README's front matter. A loop without it behaves exactly as before. | Juan, 2026-12-15 | |
| D2 | A loop in the mode has one branch, `loop/<loop>`, cut from `main`. Each concern is still built on `<loop>/<concern>` in its own worktree, and its PR targets `loop/<loop>`, not `main`. | Juan, 2026-12-15 | |
| D3 | An agent merges a concern PR into `loop/<loop>` when CI is green and a second agent, in a fresh context and not the one that wrote it, has rerun its local proof (HOLDS) and reviewed its diff with no blocking finding, both written in the PR body. This replaces the owner's review per concern, and is a new `LOOP.md` §2.1 row. | Juan, 2026-12-15 | The owner's review moves to the integration suite and the final merge |
| D4 | Inside a loop in the mode, a `needs` on another concern of the same loop is met once that concern's PR is merged into `loop/<loop>` with a HOLDS from D3 in its body. A `needs` on another loop's concern or decision is met as command-center/D50 says. | Juan, 2026-12-15 | Extends command-center/D50 for this case only |
| D5 | A long session keeps going (build, independent proof and review, merge, recompute, next ready concern) and stops only for an open design question, or a CONTRADICTS against one of the loop's shared decisions, which stops the whole loop. A CONTRADICTS local to one concern sends only that concern to design. A concern whose next step crosses a `LOOP.md` §2 gate is parked in the gate holder's queue while the others go on. | Juan, 2026-12-15 | No budget cap (D7) |
| D6 | Agents merge `main` into `loop/<loop>` whenever `main` moves. They resolve conflicts inside the loop's concerns' `touches`, and stop for the owner on a conflict anywhere else, since that is an undeclared overlap with another loop. | Juan, 2026-12-15 | |
| D7 | A long session runs locally, in a Claude Code session and its local subagents, with no budget cap. Running it on the hosted runner needs the owner's spending yes with its cost stated, as today. | Juan, 2026-12-15 | |
| D8 | The integration suite is its own section of the loop README, separate from the goals. It is written once every concern is on `loop/<loop>`, and the owner approves it, as a decision, before it runs. Each check names the claims (`<concern>/C<n>`) it covers. | Juan, 2026-12-15 | The owner chose this over writing it before the build, accepting the risk that a suite written after the build fits what was built |
| D9 | The owner deploys the head of `loop/<loop>` to staging with one command, for staging only and never production, and only one loop branch is on staging at a time. Deploying stays the owner's gate. | Juan, 2026-12-15 | Contradicts command-center/D32; see Q1 |
| D10 | When an integration check passes on staging, each claim it covers gets a staging HOLDS. A claim no check covers keeps its local rung and shows as a named gap, which the owner may accept or close. | Juan, 2026-12-15 | |
| D11 | All or nothing: `loop/<loop>` goes to `main` only when every check of the suite passes on the same served commit. A failing concern is fixed on the branch, not reverted out of it. | Juan, 2026-12-15 | |
| D12 | `loop/<loop>` reaches `main` only through the owner's merge with a merge commit, never a squash or rebase, so the branch commits staging proved, and their `Concern:` trailers, become ancestors of `main`. Evidence lines for the suite are written after that merge and cite those commits, which keeps the rule that every evidence line cites a commit on `main`. | Juan, 2026-12-15 | |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |
| Q1 | D9 contradicts command-center/D32, which deploys a service only from a commit on `main`: supersede D32 in command-center, or narrow D9? | `deploy-loop-branch`, G2 | `deploy-loop-branch` stays open and nothing deploys a loop branch |

**Q1 options**
- **Supersede D32 in command-center**: `/loop-design command-center` records a decision that a staging deploy may also take the head of a `loop/*` branch, and production still takes only `main`. D9 stands as written. (recommended)
- **Narrow D9 to a throwaway staging service**: the loop branch deploys under a separate service name, so D32 stands for the real services, at the cost of a second set of staging services and their spending.
- **Drop D9**: merge the loop branch to `main` first and run the suite on staging from `main`, which makes the suite a gate on production rather than on `main`.

## Evidence

## Shipped
