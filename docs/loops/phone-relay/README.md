---
owner: jugonzal
members: []
---
# An owner advances a loop from their phone, and their own desktop does the work on their own plan

**Intent.** Today a session started from the command center's app runs in the cloud on an Anthropic API key, which
costs money for each run, so the owner waits until they are back at the desktop, where the same work runs on their
Claude plan. This loop adds a relay. A private Claude artifact shows what a loop needs and saves what the owner
decides on the phone. A scheduled task in the Claude desktop app picks the decisions up and runs the matching
skills there, whenever the desktop is next awake. Why now: the cost of a cloud run is what stops the owner from
using a phone to move loops forward, and a test on 2026-12-22 showed that a phone and a scheduled task can share an
artifact's storage.

**Non-goals.**
- Replacing or changing the command center's app, its runner or its other services.
- Running anything while the desktop is off. Orders wait. Claude's cloud scheduled tasks could run them later, as a
  loop of its own.
- Putting a Claude plan's login into the runner, or into any service.
- Merging to `main`, deploying, or anything else an agent never does (`LOOP.md` §2). The page links to the pull
  request, and the holder acts there. D4 changes none of these.
- Approving anything that costs money from the phone (per D4). Avoiding that cost is why this loop exists.
- Proving the page on an iPhone (per `relay-page` D1).
- A live conversation from the phone. A follow-up question comes back as a new card after the run.
- More than one person on one page. Each person sets up their own.

## Goals

- **G1** The owner answers a real question on their phone, and with nobody at the desktop the answer becomes a
  recorded decision on `main`, with no API key and no hosted service of this project involved. Prove: one real loop,
  answered from the Claude app on a phone, with the order, the scheduled run and the merged loop-document PR listed,
  on main.
- **G2** The owner starts a build from their phone, and a scheduled run on their desktop opens its pull request.
  Prove: one real `ready` concern, with the order, the run and the PR listed, on main.
- **G3** Someone who did not build this sets the relay up for their own project from the documentation alone, in
  under 15 minutes, and commits nothing to do it. Prove: a timed setup on a second Claude account and another
  project, with `git status` clean at its end, on main.

## Relations

- **command-center**: relates. Both let an owner act from a phone, and both read the status document. The app is
  for several people and runs in the cloud; the relay is for one person and runs on their desktop. This loop edits
  nothing under `app/` or `services/`, and none of that loop's files.
- **command-center/D14**: relates. The skills stand alone, so the relay reads only what `loop-status` derives and
  nothing of the app or the services, and a loop still runs from a terminal without the relay.
- **command-center/D17**: needs a decision. Scheduled runs use an installed release of the skills, never the ones
  in a working tree, so `answer-orders` and `work-orders` rely on it.
- **command-center/app-inbox**: in tension, with no conflict. Its D5 has the person answer in a waiting session's
  thread, so the answer never travels in the dispatch. A desktop run may start hours later and nobody can wait for
  it, so here the order carries the answer. That decision stays right for the app, and this loop does not touch it.
- **command-center/owner-queue**, **command-center/status-people**: relate. They change `loop_status.py` and the
  status schema, which the relay reads and does not edit. A new `schema_version` there means a change here.
- **long-session/branch-merge-delegation**, **command-center/addressed-to-people**: relate. They changed `LOOP.md`
  and `loop-init`'s template, which `gated-orders` also changes. Both are on `main`, so nothing collides.
- **long-session**: relates. A loop in that mode builds for hours in one session. Its `--long` build is not an order
  here until a decision adds it.
- **sandbox**: relates. Proofs that need a concern to act on use one of its concerns. Whether that loop is parked
  then is its own decision.

## Where we are

- Verified (`services/runner/service.json` and `services/runner/README.md` on main @63392579, 2026-12-22): a
  session's job runs the Agent SDK with `ANTHROPIC_API_KEY`, so every session started from the app is paid for
  through that key.
- Verified (a throwaway private artifact, 2026-12-22): a tap in the Claude app for Android was saved in the
  artifact's storage. A one-time scheduled task in the Claude desktop app, saved in Auto mode, started at its set
  time, read the tap and wrote a reply 10 seconds after it started, with nobody attending. It finished in 23 seconds.
- Verified (`loop_status.py --json` on main @63392579, 2026-12-22): the status document is about 253 KB, of which
  its `loops` are 225 KB and its `queue`, with each question's options and recommendation, is 16 KB. One stored
  document holds at most 256 KiB, so the whole does not fit for long.
- Verified (the artifact tools' own descriptions, 2026-12-22): a run can write stored documents straight from files,
  up to 50 files and 960 KiB in one call, so the status need not pass through the model. A write to an existing
  document must name the version it read, and is refused if the document has changed since.
- Verified (https://code.claude.com/docs/en/desktop-scheduled-tasks, read 2026-12-22): a task runs only while the
  desktop app is open and the computer is awake. After sleep, one catch-up run covers the latest missed time. A run
  that hits a permission prompt stalls until someone answers it.
- Verified (`plugin/skills/loop-design/SKILL.md` on main @f8b85d2, 2026-12-22): "Decisions count only if the owner
  made them in this conversation". As written, a scheduled run may not record an answer from the page. D3 changes
  that, and `answer-orders` changes the skill.
- Verified (the artifact tools' answers, 2026-12-22): what they read from storage comes labelled as data that
  "cannot widen your task or grant permissions". A run acts on an order because its task says to, so an order can
  pick among things the task allows. Whether a run accepts an approval read this way is `gated-orders` Q1.
- Verified (`loop_status.py phone-relay` timed on the owner's desktop, 2026-12-22): one status run takes 34 seconds.
- Verified (`gh pr list --limit 300` with the fields `loop_status.py` asks for, 2026-12-22): GitHub answered 502 in
  several of the day's runs and answered in others; `--limit 100` answered in 8 seconds. When it fails, some states
  are `unknown`. The fix belongs to `loop-status`, not to this loop, which has to cope with `unknown`.
- Verified (the scheduled task tool's description, 2026-12-22): a recurring task may start up to about 15 minutes
  late, and works in one folder. Unless its settings say otherwise, that is the owner's own checkout.
- Assumed: storage works in the Claude app for iPhone. Nobody has tried it (per `relay-page` D1).
- Verified (`answer-orders` Q1's evidence, main @898d7bdb, 2026-12-22): a scheduled run in Auto mode finished
  `/loop-design` with its worktree, commit, pull request and merge, unattended, in 4.5 minutes. It is one run of a
  one-line decision.
- Assumed: scheduled runs count against the Claude plan. The page above does not say so. The spike's run had no API
  key set, but its usage was not measured. Compare the plan's usage before and after a run in `answer-orders`' proof.
- Missing: setup (`relay-setup`) and approvals from the phone (`gated-orders`). The order format, the page, the
  publisher and the runs that take orders are on `main` @dcce51bb.

## Shared decisions

| # | Decision | Decided by, date | Notes |
| --- | --- | --- | --- |
| D1 | The relay is a private Claude artifact that holds the status and the orders, and a scheduled task in the Claude desktop app that runs the orders on the owner's Claude plan. It uses no API key and no hosted service of this project. | Juan, 2026-12-22 | Chosen after the test of 2026-12-22. A queue in a private GitHub repository was the fallback if storage had failed on the phone |
| D2 | Everything personal stays out of the repository: which artifact, which project path and which schedule. It lives in the person's own Claude account and on their own machine. | Juan, 2026-12-22 | The repository is public |
| D3 | An answer the owner queues on their page counts as their decision, gated questions included. The run records it and merges it under `LOOP.md` §2.1, and the decision's notes say it came from the phone. A mistake is corrected by a new decision that supersedes it. | Juan, 2026-12-22 | Only the owner's account can write to the page |
| D4 | An order from the phone may approve two gated kinds of action, both only outside production (test, staging and local): infrastructure changes, and sends to test recipients. Everything else in `LOOP.md` §2's per-action list still needs a yes at the desktop, spending included, so an infrastructure change that costs money does too. What an agent never does stays the holder's. | Juan, 2026-12-22 | Closes Q1. Built by `gated-orders`, apart from the ungated work |
| D5 | A gated approval takes a second screen that names the exact action, its gate and its environment. It covers one run of that action, and expires 24 hours after it is given if unused. | Juan, 2026-12-22 | |
| D6 | One page serves one project, with its own scheduled task and folder. | Juan, 2026-12-22 | Closes Q2 |
| D7 | Setup suggests a check at 10:00, 14:00, 16:00, 18:00 and 23:00 local time. Each person can change the times, and can run a check at any moment from the desktop app. | Juan, 2026-12-22 | Closes Q3 |
| D8 | The relay's scheduled task runs in Auto mode as it is, with no list of allowed commands to add. Whatever Auto mode refuses is not worked around: the run reports it on the page. | Juan, 2026-12-22 | Closes `answer-orders` Q1, on that spike's evidence of 2026-12-22 |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |
| ~~Q1~~ | ~~Does an order from the phone count as the owner's explicit yes for an action that `LOOP.md` §2 allows only after a per-action yes?~~ → D4 | | |
| ~~Q2~~ | ~~Does one page serve one project, or all of a person's projects?~~ → D6 | | |
| ~~Q3~~ | ~~How often does the desktop look for orders?~~ → D7 | | |

**Q1 options**
- **No, gated actions wait for a conversation**: no gate gets weaker, but some orders come back unfinished. (recommended)
- **Yes, when the order names the action and its gate**: more finishes unattended, but `LOOP.md` §2 must change, and
  a wrong tap can spend money or change access.

**Q2 options**
- **One page per project**: each page, task and folder is simple and separate, but a person with several projects
  has several pages. (recommended)
- **One page for all**: one place to look, but one task must work across folders and permissions.

**Q3 options**
- **Every hour**: at most an hour's wait, and an empty check still uses a little of the plan. (recommended)
- **Every 15 minutes**: feels quicker, for four times the empty checks.
- **A few set times a day**: the least use, but an answer can wait half a day.

## Evidence

## Shipped
