---
name: loop-ship
description: Prepare a deploy to a shared environment (staging, production) for the owner to perform, then check what the environment actually serves afterwards. Finds every merged concern the environment does not serve yet, writes a brief (what goes out, proof so far, the manual steps the concerns declared as effects, risks, rollback, verify commands), stops for the owner, and after the deploy runs read-only verification and records a ship line in each concern. Use when work is merged and ready to go out, before a deploy, right after one, to brief a long-session loop's branch for staging and its merge to main, or when the owner says "ready to ship", "deploy to staging/prod", "what's going out", "check the deploy", or runs /loop-ship.
license: MIT
metadata:
  author: architect-loop
  version: "0.2"
---

# loop-ship

Make shipping a short, well-informed human act, then check that it really happened.

## Boundary

**Shipping belongs to the owner.** This skill never merges code, deploys, runs migrations against a shared
environment, changes secrets or flips production flags, even if it technically could and even if the owner says
yes in passing. It prepares, stops, and verifies. The only exception is an action listed in `LOOP.md` §2.1,
followed exactly as written and no further.

After a verified deploy it appends `ship` lines to the concerns' Evidence through a PR that changes only
`docs/loops/`, and merges that PR itself under `LOOP.md` §2.1 once `scripts/check_loop_pr.sh` from the
loop-status skill passes. It will pass only if the served commit is on `main`. If an environment serves
something that is not on `main` (a hotfix branch, say), that is a finding for the owner, not something to record.
Before merging, run `gh pr checks <n> --watch` and allow it ten minutes. If it says no checks are reported yet,
run it again. Do not end the turn before it answers. Merge only when every check passed; otherwise leave the PR
for the owner and say which check failed.

**Without `LOOP.md`:** nothing is delegated. Ask the owner how each environment reports its served commit, leave
every PR for the owner, and mention `/loop-init` once.

## Steps

### Before: the brief

1. **Find what goes out.** Run `/loop-status`. Read the environment's served commit (`LOOP.md` §3), take the
   candidate (usually `origin/<main>`), and list every concern, across all loops, whose work is in
   `<served>..<candidate>`, plus any commits there that belong to no concern. If you cannot learn the served
   commit, say so; that is a finding in itself. For a loop in long-session mode, see "A loop branch" below.

2. **Write the brief.** Put it in the promotion PR's body if the project ships through PRs, otherwise in chat:

   ```text
   Ship: <env> ← <sha>   (<n> concerns, <m> PRs)
   Concerns:  - <loop>/<concern>: <title> (#<pr>, …)
   Unowned:   - <commits on main that belong to no concern, if any>
   Proven:    <each concern's verdicts so far, with rung and where>; UNPROVEN claims listed
   Manual steps (owner), in order: <every effect the concerns declare: migrations, secrets, settings>
   Risks:     <what could break, who would notice, how fast>
   Rollback:  <exact steps; what does NOT roll back: data, sent messages, external state>
   Verify:    <commands to run after the deploy, and what each should print>
   ```

   The manual steps come from each concern's `effects`. A gate that appears in a PR but in no concern's
   `effects` is a finding: flag it.

3. **Flag anything that should block**: an UNPROVEN claim that matters on this environment, a contradicted
   concern in the batch, a migration without a rollback, an undeclared effect, a deploy script changed in the
   same batch as the code it deploys. Recommend splitting the batch when it would reduce the blast radius.

4. **Stop** and wait for the owner. Do not proceed on silence.

### After: verify what the environment serves

5. When the owner says it is deployed, **read the served commit** and check it is the one in the brief. Then
   **run the verify commands** from the brief and `LOOP.md` §3, read-only. Check what users depend on, not only
   a health endpoint: the served version, each concern's actual behaviour, TLS, background workers, and the logs
   for new errors since the deploy.

6. **Compare against the brief.** Report every difference plainly, with the command and its output. Do not
   redeploy or "fix it quickly": hand off to `/loop-diagnose`, and if users are affected, recommend a rollback to
   the owner.

7. **Record and hand off.** Append one line to the Evidence of each concern that shipped:
   `- YYYY-MM-DD · ship · verified · <env> @<served-sha> · <what was checked>` (or `FAILED`, with what failed), on a
   `docs/ship-<env>-<date>` branch. Open the PR and merge it as described in Boundary. Then hand off to `/loop-prove <loop>/<concern> <env>` for each
   claim that should now be proven there.

### A loop branch (long-session mode)

`/loop-ship staging <loop>`, for a loop whose README has `mode: long-session`, ships the head of `loop/<loop>`
instead of `<main>`. Staging only: a loop branch never goes to production or any other environment, and reaches
them only through `<main>`. Only one loop branch can be on staging at a time: if staging serves another loop's
branch, say so; that loop graduates first, or the owner puts staging back on `<main>`.

8. **Brief the loop branch.** The candidate is `git fetch origin && git rev-parse origin/loop/<loop>`, not
   `origin/<main>`. Write the brief as in step 2, with these differences:
   - **Concerns:** every concern PR merged into `loop/<loop>`, with the independent verdict lines from its PR body
     (`Independent C<n>: …`, `Independent review: …`). A concern without an independent HOLDS for each claim and a
     review with no blocking finding is not integrated: flag it as blocking.
   - **Integration:** the loop README's Integration section, each check with the claims it covers and the decision
     that approved it. If the section is missing or the owner has not approved it, stop and point at
     `/loop-design`: an unapproved suite does not run. List every claim no check covers as a named gap, at its
     local rung, for the owner to accept or close.
   - **Manual steps:** every concern's `effects`, as in step 2.
   - **Deploy:** one line per service the loop changes, with the project's own deploy command from `LOOP.md` §4
     and the head as the commit (for example `deploy.sh <service> staging <head>`), plus any service that must
     run the same head.
   - **Verify:** each service's served-commit command from `LOOP.md` §3 with the head, then the suite's checks,
     which `/loop-prove` runs.

   Then stop for the owner, as in step 4.

9. **Recommend one thing.** Once the owner has deployed and `/loop-prove` has run the suite, read every service's
   served commit again.
   - **Every check passed, all on the same served commit:** recommend that the owner merge `loop/<loop>` into
     `<main>` with a merge commit, never a squash or a rebase, so the commits staging proved, and their `Concern:`
     trailers, become ancestors of `<main>` and every evidence line can cite one. Recommend nothing else: no
     partial merge, no cherry-pick.
   - **Any check failed, or the checks ran on different commits:** recommend no merge. The loop goes to `<main>`
     whole or not at all, and a failing concern is fixed on the branch, not reverted out of it. Hand off to
     `/loop-build` if the cause is known or `/loop-diagnose` if not, then brief the new head again.

10. **After the owner's merge,** check that the served head is on `<main>`
    (`git merge-base --is-ancestor <head> origin/<main>`). If it is not, the branch was squashed or rebased: that
    is a finding for the owner, and nothing is recorded. Otherwise write a ship line for each of the loop's
    concerns as in step 7, citing the served head, now on `<main>`, and hand the suite's verdicts to `/loop-prove`.

## Notes

- A deploy that succeeded is not a claim that holds. Step 5 exists because the two diverge, and `/loop-status`
  keeps "shipped" and "done" apart for the same reason.
- If verification needs something only the owner has (a real device, a store build, a vendor dashboard), list it
  as an owner check that says exactly what to look at.
