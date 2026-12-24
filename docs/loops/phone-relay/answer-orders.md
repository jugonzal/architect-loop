---
needs: [order-contract, phone-relay/D1, phone-relay/D3, phone-relay/D8, command-center/D17]
touches: [plugin/skills/loop-relay/references/answers.md, plugin/skills/loop-relay/scripts/claim.py, plugin/skills/loop-design/SKILL.md, tests/test_relay_claim.py]
effects: [a plugin release that has this skill cut and installed on the owner's desktop for the proofs (the owner cuts it; gates: release)]
ships-to: main
---
# An answer given on the phone becomes a recorded decision with nobody at the desktop

## Done when

- **C1** A scheduled run turns a queued answer into a numbered decision in the right file, in the owner's words,
  through `/loop-design`, marked as given from the phone, and merges its loop-document PR under `LOOP.md` §2.1 (per
  phone-relay/D3). Prove: one answer queued from a phone, to a `sandbox` question with the run and the merged PR
  listed, or to a question of another project of the owner's with that project left unnamed (per D1), from main.
- **C2** An order runs at most once. Two runs that overlap never both run it, and an order whose run died is shown as
  interrupted, not run again silently. Prove: tests of each change of an order's state, by CI on main, then two runs
  started together on one order.
- **C3** An order that cannot finish says why on the page: a permission it lacked, a gate it reached, or a follow-up
  question, which becomes a new card. Prove: one order for each of the three, from main.

## Design

### Approach

- **The skill's rule changes** (per phone-relay/D3): `loop-design` accepts a decision made in the conversation, or in
  an order that `/loop-relay` hands it from the owner's own page. Nothing else counts, and it still never answers for
  the owner.
- **One answer, one pass:** the run records the chosen option and the note, updates what the decision changes, and
  merges. It never waits for a reply. A follow-up is written as an open question with options, so the next published
  status makes it a card (C3).
- **Its own worktree** from `origin/main` for each order, so the owner's checkout is never touched.
- **Taking an order** (C2): `claim.py` prints the write that moves it from queued to taken, with the version just read.
  A check that finds an order taken more than 6 hours ago marks it interrupted. The 6 hours is an estimate, to be
  corrected from real runs. The owner decides whether to queue it again.
- **Permissions** (per phone-relay/D8): the run works in Auto mode with nothing added. If Auto mode refuses a command,
  the run does not try another route: it stops that order and puts the command and the refusal on the page (C3).
- **Plan usage:** C1's proof also compares the Claude plan's usage before and after the run, which the README assumes.

Rollback: revert the PR, which restores `loop-design`'s rule. Decisions already recorded stay, as the owner's.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |
| D1 | A scheduled check on another project of the owner's counts as proof of this concern. The evidence line says what was seen, and leaves out the project's name, pull requests, commits and content. | Juan, 2026-12-23 | Such a line cannot be checked from this repository, so it says so. Rejected: only `sandbox` answers, which need a second scheduled check for this repository |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |
| ~~Q1~~ | ~~Under which permission set-up does a scheduled run finish `/loop-design` with its commit, pull request and merge, with nobody attending? (a spike: try each)~~ → phone-relay/D8 | | |

**Q1 options**
- **Auto mode as it is**: nothing to set up, but its safety check may stop a push or a merge. (recommended)
- **Auto mode with a short list of allowed commands**: fewer stops, but each person must review and add the list.
- **Prepare only, and merge by hand**: the fewest permissions, but every answer leaves a PR waiting for the owner.

## Evidence

- 2026-12-22 · Q1 · HOLDS · rung 1 · local @898d7bdb · Auto mode as it is was enough: one scheduled desktop run, with no allowed commands added in the user settings, recorded an answer queued from a phone as `sandbox/design-target` D2 through `/loop-design`, then committed, pushed, opened PR #186, waited for its checks and merged it, in 4.5 minutes (00:41:20Z to 00:45:45Z) with no refusal and no prompt. One run of a one-line decision, so a longer or gated one is untested. The other two set-ups were not tried. No API key was set in the environment or the user settings, but plan usage was not measured before and after, so whether a run counts against the Claude plan is still not shown directly
- 2026-12-23 · C1 · UNPROVEN · rung 1 · main @eef6b02 · Proven but for the schedule. With the skills of release 0.9.0 (the tag is eef6b02), a relay check took one answer the owner had queued on their phone, to `gated-orders` Q1, and `/loop-design` recorded it as `phone-relay/gated-orders/D1`, marked as from the phone. PR #196 changed one file under `docs/loops/`, passed its checks and was merged by the run. Taken at 17:30:04Z and done at 17:34:01Z. The check was run in an attended desktop session, not by a schedule, and the question was not a `sandbox` one · needs owner: allow a scheduled check, and queue an answer to a `sandbox` question for it
- 2026-12-23 · C1 · HOLDS · rung 1 · main @eef6b02 · A scheduled check in Auto mode, with nobody attending and the skills of release 0.9.0 (its tag is eef6b02), took several answers that the owner had queued from their phone, some as a chosen option and some in the note. `/loop-design` recorded each as a numbered decision in the right file, marked as from the phone, and the run merged each loop-document PR after its checks passed. It reported no refusal. The project is another one of the owner's (per D1), so its PRs are not listed here and cannot be checked from this repository; the merged changes, the page's record of each order, and the later part of the run's transcript with its report were read back in a separate session. Release 0.10.0 has since changed `loop-design`, so this needs one more answer on that release

## Shipped
