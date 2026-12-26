---
name: loop-status
description: Work out what is true right now for every loop and concern in docs/loops/, from facts instead of documents. It reads git, pull requests, what each environment serves and the evidence lines, derives each concern's state, shows the owner's queue and what agents can start now, flags drift, and records Shipped notes, corrections and memory on the owner's yes. Read-only until then. Use whenever anyone asks where things stand, "is this done?", "what's next?", "what's deployed?", "are the docs right?", before planning on top of old docs, after a deploy, to close out finished work, or runs /loop-status.
license: MIT
metadata:
  author: architect-loop
  version: "0.2"
---

# loop-status

Compute where everything stands, every time, and say what to run next.

Nothing in `docs/loops/` records whether a concern is claimed, built, merged, shipped or done. This skill
derives it from facts: branches, pull requests, commits on `main`, what each environment serves, and the
evidence lines that record what no command can re-observe. A missed event changes nothing, because each run
reads the current state of the world instead of a stored flag. If you remember one command, remember this one.

## Boundary

**Read-only until the owner says yes.** It runs only read commands: `git` (including `git fetch`), `gh`, and
the served-commit and verify commands in `LOOP.md` §3 for environments agents may read. It never reruns an
expensive proof (it says "re-prove" instead), never changes an environment, and never edits a file before the
record step. Running it twice with nothing changed in between prints the same board.

**Without `LOOP.md`:** use git and pull requests only, treat `main` as the only environment, say that merged
and shipped cannot be told apart, and mention `/loop-init` once. **Without `docs/loops/`** but with generation 1
proposals (a `**Status:**` line and `Step n` headings in `docs/proposals/`), say so and suggest `/loop-init`,
which upgrades the project.

## Scope

- `/loop-status`: every loop. Active loops in full, backlog and parked loops one line each.
- `/loop-status <loop>`: that loop's board.
- `/loop-status <loop>/<concern>`: one concern, showing every fact and the command that produced it.
- `/loop-status audit [<path>]`: a full audit of documents outside `docs/loops/` (runbooks, memory, READMEs);
  see "Audit" below.

## Steps

Steps 1 to 6 are one script, [scripts/loop_status.py](scripts/loop_status.py) (Python 3, standard library only).
Run it from the repository's root: `python3 <this skill>/scripts/loop_status.py` gathers the facts, derives every
state and prints the board of step 9; `<loop>` or `<loop>/<concern>` narrows the board, and `--json` prints the
status document that [scripts/status.schema.json](scripts/status.schema.json) describes instead. Gathering and
deriving are separate: `loop_status.py gather > facts.json` writes the facts document, and
`loop_status.py derive --facts facts.json` derives from it alone, so the same facts always give the same board,
whoever gathered them. The steps below say what it reads and how it decides, and the table in step 4 is its
specification. Read its board, then do what only reading can (the first and last checks of step 8), and report.
If the script cannot run, gather the same facts with the commands below and apply the table by hand.

1. **Gather facts once, read-only.** `loop_status.py gather` runs these, and nothing that writes:
   - `git fetch --prune`, then the main branch's SHA (`git rev-parse origin/<main>`). The loop documents and
     `LOOP.md` are read as they are on that commit, never from the working tree.
   - For each environment in `LOOP.md` §3 that agents may read, its served commit, using its command. If the
     command fails or is missing, the environment's state is *unknown*. Say so, and never guess.
   - Pull requests in every state, however old: `gh api graphql`, the newest 300 in full, 50 a page, then the older
     ones without their changed files and checks, 100 a page. Of the older ones, the open ones and those that name a
     concern (by branch, or by a `Concern:` line) are kept, and their changed files are read, 50 pull requests a
     request. Checks are read only for the open ones; the others' are `unknown`. A request that GitHub fails to answer
     (a 5xx or a timeout) is made again up to three times, at half the size each time; if any still fails, the whole
     list is unreadable. Repeat for any other repository named in a `touches` or `prs` entry, and fetch any PR listed
     in a `prs` entry that the list did not return with `gh pr view <n> --json <the fields below>`. By hand, never ask
     for every field at once, because GitHub often answers that with a 502. Run
     `gh pr list --state all --limit <n> --json <fields>` three times and join the answers by number: with
     `number,title,headRefName,baseRefName,state,isDraft,mergeCommit,body,url` and a limit above the number of pull
     requests, then with `number,files` and with `number,statusCheckRollup`, both with a limit of 300. For an older one
     that names a concern, run `gh pr view <n> --json files`, and add `statusCheckRollup` if it is open.
   - Commits on main that carry a trailer: `git log origin/<main> --format='%H%x09%(trailers:key=Concern,valueonly,separator=%x2C)'`.
   - CI for the main branch's head, from `LOOP.md` §4 or `gh run list --commit <sha>`.
   - The answers to the questions steps 3, 4 and 8 ask of git: `git merge-base --is-ancestor`,
     `git log <a>..<b> -- <touches>` and `git merge-base`, or for another repository
     `gh api repos/<owner>/<repo>/compare/<a>...<b>`.
   - For each open loop-document PR, `scripts/check_loop_pr.sh` run on its head in a throwaway clone.

   A fact that cannot be read is kept with its error, so whatever depends on it derives as `unknown`. When
   pull requests cannot be read, the next step follows the error: wait and run again when GitHub or the network
   failed, and sign in to `gh` otherwise.

2. **Read every loop.** Each folder in `docs/loops/` is a loop: `README.md` plus one file per concern. Parse
   each README's front matter (`owner:`, the loop's one owner, and `members:`, the others who see its items, each
   a GitHub login; `parked`; `mode: long-session`, which gives the loop the branch `loop/<loop>` and an
   Integration section), each concern's front matter (`needs`, `touches`, `effects`, `ships-to`, `prs`,
   `parked`), its claims (`C#` under Done when), its decisions and questions, and its evidence lines. Questions
   are read by [scripts/questions.py](scripts/questions.py), with their options, recommendation and default. A
   `ships-to` names a row of `LOOP.md` §3, such as `main`, `staging` or `production/<service>`, and is looked up
   by that name.

3. **Link work to each concern.** Its work is the union of: pull requests whose head branch is
   `<loop>/<concern>`, or whose body carries `Concern: <loop>/<concern>`; commits on main with that trailer; and
   anything listed in `prs`. A PR or commit that changes only files under `docs/loops/` is never work, even when it
   names the concern: evidence lines, a Shipped note or a design describe the work, and are not part of it. For a
   merged PR, the commit that counts is its merge commit (`mergeCommit`), and a PR counts as merged only if that
   commit is on main (`git merge-base --is-ancestor <sha> origin/<main>`). GitHub's "merged" is not enough: a stacked PR can merge into another branch, where nothing deploys.
   The branch `loop/<loop>` of a loop in long-session mode, its pull request into main and its merge commit there
   belong to the loop and are never a concern's work, even where `loop/<loop>` reads as `<loop>/<concern>` (in a
   loop named `loop`). A PR merged in
   another repository counts as merged when its merge commit is on that repository's main (the compare API says
   `ahead` or `identical`), and for `ships-to: main`, that main serves it.

   Without `gh` (not installed, not authenticated, or a host other than GitHub), link from git alone: a PR's work
   on main is the commit whose subject ends `(#N)` (a squash merge) or starts `Merge pull request #N` (a merge
   commit), branches come from `git branch -r`, and anything only the host knows (open PRs, drafts, CI) is
   `unknown`. Say which facts came from git alone.

4. **Derive each concern's state.** Check the rows from top to bottom; the first that matches wins.

   | State | When (facts) | Next |
   | --- | --- | --- |
   | parked | Front matter has `parked: D<n>` | Nothing. Show what the decision says would unpark it |
   | contradicted | A claim's latest verdict is CONTRADICTS, and no decision is dated after it | `/loop-design <loop>/<concern>` (or `/loop-diagnose` when the cause is unknown) |
   | open | A question that blocks a claim is unanswered, or a decision in `needs` has been superseded; or nothing is built yet and the contract lacks Done when, `touches` or `ships-to` | `/loop-design`. The owner answers |
   | blocked | Nothing is built yet, and a concern in `needs` is not met | `/loop-prove` on that concern, on the lowest of its own rows that serves it; when none does, or its work is not on main, that concern's next step |
   | ready | Nothing is built yet: no linked PR, no `<loop>/<concern>` branch, no commit with its trailer | `/loop-build <loop>/<concern>` |
   | integrated | Its loop has `mode: long-session`, a linked PR merged into `loop/<loop>` carries in its body an independent HOLDS for every claim and `Independent review: no blocking finding` (`docs/method.md`, Long-session mode), and none of its work is on main | Nothing until `loop/<loop>` reaches main: its Integration suite passes on staging, then the owner merges it with a merge commit |
   | building | A linked PR is open, or the branch exists, and none of its work is on main. In a long-session loop, also a PR merged into `loop/<loop>` without every independent verdict (drift too) | The PR's next step: build, review, or the owner merges once the proof in its body holds and CI is green |
   | merged | Its work is on main, and its `ships-to` environment does not serve it yet | Prove on any of its own rows below `ships-to` that serves it, then `/loop-ship <env>` |
   | shipped | `ships-to` serves its work, and some claim has no current HOLDS there | `/loop-prove <loop>/<concern> <env>` |
   | stale | Every claim had a current HOLDS there, but code under `touches` or a decision in `needs` has changed since | `/loop-prove` again |
   | done | Every claim has a current HOLDS on `ships-to` | Offer a Shipped note if it has none |

   A concern that is already built is never shown as open or blocked because of a gap in its contract or its
   `needs`. Those gaps are drift (step 8), so the board never hides how far the work has got.

   Definitions:
   - **Serves:** the environment's served commit has every one of the concern's merge commits as an ancestor.
     For `ships-to: main`, the main branch's head serves whatever is on main, including a PR merged in another
     repository whose merge commit is on that repository's main (step 3).
   - **Its own rows:** the rows of `LOOP.md` §3 that run a concern's code, the only ones the board names as a
     place to prove it. For `ships-to: main`, `main`. Otherwise every row other than `main`, listed no higher than
     `ships-to`, whose name has the same part after the `/` as `ships-to` (or no `/`, when `ships-to` has none):
     for `ships-to: staging/status`, `local/status` and `staging/status`, never `staging/runner`. Rows built from
     one repository serve every concern on main by ancestry, so serving alone never makes another service's row a
     place to prove it.
   - **Current HOLDS for a claim on an environment:** its latest evidence line is HOLDS there, its commit is an
     ancestor of the served commit, and `git log --no-merges --format=%h <proof>..<served> -- <touches>` prints
     nothing. Merges are left out because an environment that CD serves from its own branch takes main through a
     merge per deploy, and those merges change nothing of their own.
     A claim whose Prove ends in CI, or CI on main (however `main` is written), holds at rung 5 when CI is green
     on the main branch's head, with no line needed.
   - **Met, for a concern in `needs`:** it is done; or it is integrated and in the same long-session loop as the
     concern that needs it (long-session/D4); or its work is on main and each of its claims holds on some
     environment of `LOOP.md` §3: its latest line there is HOLDS, its commit is on main, and
     `git log --no-merges --format=%h <proof>..<main> -- <touches>` prints nothing. A claim whose Prove names CI
     holds this way while CI is green on the main branch's head. A contradicted need is never met. This is decided from
     evidence, not from what an environment serves now, so a need proven on a lower or a local environment
     unblocks what needs it, while done still waits for its `ships-to`.
   - A line marked `@?` (migrated without a commit) never counts as a HOLDS, but a CONTRADICTS still counts,
     with or without a commit: a contradiction is a reason to stop, wherever it was seen. A claim with only
     UNPROVEN lines is not proven.
   - **Unknown is a state too.** If a fact cannot be read (the environment is unreachable, `gh` is not
     authenticated), show `unknown`, name the missing fact, and never fill the gap from a document. In a
     long-session loop, without pull requests a concern whose work is not on main is `unknown`: integrated and
     building cannot be told apart from git alone.
   - **A loop branch** (long-session mode) is read from git and the served commits, for each loop with the mode:
     its head; whether it is **on main** (it graduated: its merge into main is on main's first-parent line, or its
     PR into main or a concern PR into it has its merge commit on main; and its head, if it still exists, is an
     ancestor of main); and its **integration run**, each staging row of `LOOP.md` §3 that serves its head. Once
     it is on main, each claim its Integration section covers that has no staging HOLDS at a commit on main, and
     each claim no check covers, is a named **gap** for the owner to accept or close (long-session/D10).
   - **Code reading is the weakest rung.** If `touches` changed but no evidence covers the change, read the code
     and report what you infer at rung 6 ("C1 may already hold; prove it"). Never count an inference as a HOLDS.

5. **Derive each loop's state.** **parked** if its README has `parked: D<n>`. **open** if it has no concerns at
   all (a migrated loop whose generation 1 plan had no step headings, say); next: `/loop-design <loop>` cuts them.
   **backlog** while none of its
   concerns has a decision, linked work or evidence; shared decisions recorded while planning do not count, so a
   loop stays in the backlog until someone designs or builds one of its concerns. **done** when every concern is
   done and every `G#` has a current HOLDS. Otherwise **active**. **Unknown is a loop state too**: when which of
   these holds rests on a fact that cannot be read (every concern is done or unknown, a goal's environment cannot
   be read, or a loop that would be in the backlog has linked work that cannot be read), the loop is `unknown`,
   names what is missing, and is never guessed as active.

   **Then ask about each quiet loop.** A loop is quiet when it has not moved for 28 days and is neither done nor
   parked. It last moved on the latest of these days: the last commit on main that changed `docs/loops/<loop>/`
   (evidence, decisions and design included), its linked work reaching main, and the head of any branch of its
   concerns (or `loop/<loop>`). An open pull request that is linked to it, or that changes its documents, means it is
   moving now. When any of those dates cannot be read, or the loop's state is `unknown`, it is not offered: a loop is
   never called quiet by guess. By hand, read the days with
   `git log --first-parent -m -1 --format=%cs origin/<main> -- docs/loops/<loop>`, the pull requests' `mergedAt` and
   `git for-each-ref`.

   Each offer says when the loop last moved, what parking would hide (cards, agents' steps, contradicted claims), and
   which unfinished concerns of other loops need it. When every concern that is not parked is shipped, stale or done,
   its work is all live: say that parking closes it out, and list each claim and goal with no current HOLDS. Only the
   owner answers, with `/loop-design <loop> park` or `/loop-design <loop> keep`. Never park a loop because it is quiet.

6. **Find what needs the owner**, across every loop in scope, and sort it by how many concerns each item
   unblocks (counting through `needs`, across loops too). The script's `queue` holds one item for each thing
   below, with the facts it rests on and, for the last five kinds, the command to run:
   - open questions, each with its recommendation and what it blocks;
   - PRs that are ready for review, with CI green and the proof in their body;
   - concerns that are merged and waiting to ship, with their declared `effects` as manual steps (one item per
     gate they cross, below);
   - UNPROVEN claims that wait on a person: a device, an account, a production read. The line ends
     `· needs <who>: <what>`, where `<who>` is a GitHub login, `owner` (the loop's owner) or `gate:<key>` (that
     gate's holder); `agent` means an agent can close the gap, and queues nothing. A line without the segment
     waits on the loop's owner and is drift (step 8), so the queue never drops a gap silently;
   - facts only a person can read: a `LOOP.md` §3 row agents may not read, or one with no served-commit command,
     while an unfinished concern is `unknown` because of it. One item per row, naming the concerns resting on it;
     a row no unfinished concern rests on gives none;
   - contradictions that need a call (redesign, or roll back), and any evidence line that says it contradicts a
     shared decision, which escalates to the loop as a question;
   - loop-document PRs that `scripts/check_loop_pr.sh` refused;
   - concerns that lead to no one, found last: every concern that is neither done nor parked must lead to an item
     above or to a step in step 7, unless an open PR holds it, it is `unknown` on a fact the next read may find, or
     it is blocked on a need that leads somewhere. One that does not is a `stuck` item for its loop's owner, so
     Needs you is never empty while work waits on a person.

   Then [scripts/addressing.py](scripts/addressing.py) addresses each item: the gate it crosses (`gate`), the one
   person it waits on (`waits_on`) and who else sees it (`visible_to`). A person is their GitHub login.

   **Keys and holders.** Each gate line in `LOOP.md` §2 names its key and its one holder, as in
   `**Secrets** (key: secrets; holder: <login>): creating, rotating, reading production values`. The keys are
   `merge`, `deploy`, `migration`, `release`, `store`, `money`, `spending`, `identity`, `secrets`, `legal`,
   `infra` (DNS, certificates, firewall and cloud IAM), `prod-data` and `send`, plus any a project adds. An effect
   is one phrase without bare commas, ending with a parenthesis whose last part names the gates it crosses:
   `(the owner rotates it; gates: secrets, infra)`. Keys match exactly.

   **gate.** A review and a refused loop-document PR cross `merge`. A ship is split by gate: one item,
   `ship/<environment>/<key>`, for each key other than `merge` and `deploy` that its concerns' effects name, with
   the effects that name that key as its manual steps; plus one, `ship/<environment>`, that crosses `deploy`, with
   the effects that name `deploy` or no other gate. A question crosses the key its Question cell ends with,
   `(gates: <key>)`, when it names exactly one. A proof crosses the key its line names as `gate:<key>`, when §2
   defines it. A record, any other proof, a fact, a stuck concern and a contradiction cross none.

   **waits_on.** The login a proof's line names, else the holder §2 names for the item's gate. An item that
   crosses no gate, or a gate §2 names no holder for, waits on its loop's owner: `owner:` in the loop README's front matter, or else the login `LOOP.md`
   §1 gives in parentheses after the owner's name, as in "Ana (ana on GitHub)". An item that spans loops with
   different owners waits on §1's. When no one is named, it is null: never guessed.

   **visible_to.** The `members:` of the item's loop, who see it but do not act on it.

   **A key §2 does not define is not a gate.** It is drift, and the item crosses no gate by it (an effect that
   names only such keys is a step of the deploy item). While §2 names no keys at all, the keys above stand in: an
   item still crosses the gate its key names when the key is one of them, it waits on its loop's owner, and one
   drift line says §2 names no keys.

7. **Find what agents can start now**: `ready` concerns (build), `shipped` and `stale` ones (prove), the proofs
   that would meet a blocked concern's needs (prove), and concerns with an incomplete contract (design can draft and gather questions). A proof
   whose unproven claims all wait on a person is left out: its queue item carries the command. Several of these can
   run at once, one agent and one worktree each.

8. **Look for drift**, cheaply. The script flags the eight checks in the middle of this list, and evidence lines and
   questions it cannot read; the first and the last need reading, so do those yourself. Flag:
   - "Where we are" text in a loop or concern that the code under its `touches` now contradicts;
   - two concerns that are both not yet merged (open, blocked, ready or building), in this loop or across active
     loops, with overlapping `touches` and no `needs` between them. Concerns already on `main` cannot collide;
   - a linked PR that changes files outside its concern's `touches`;
   - an UNPROVEN line that does not end with `· needs <who>: <what>`, which step 6 sends to the loop's owner;
   - a concern built against a contract that changed after its branch started;
   - a built concern whose contract lacks `touches` (staleness and overlap cannot be checked) or `ships-to`, or
     that is being built while a concern it `needs` is not met;
   - addressing step 6 cannot do as written: `LOOP.md` §2 naming no gate keys (one line); once it names keys, a
     key it defines twice, or an effect or an open question naming a key it does not define; a question naming
     more than one key; an `owner:` or `members:` entry that is not a GitHub login; and loops whose items wait on
     no one, because they have no `owner:` and `LOOP.md` §1 gives the owner no login;
   - a loop branch no integration run explains: the head of a `loop/*` branch that no long-session loop owns
     served anywhere, a loop branch served on any row but staging, or two loop branches on staging at once
     (long-session/D9); a loop whose concerns' work is on main while the head of `loop/<loop>` is not an ancestor
     of main, which means a squash or a rebase (long-session/D12, D16); and a concern PR merged into `loop/<loop>`
     without every independent verdict (long-session/D3);
   - a parked loop whose work reached main after the day its decision parked it: it is alive again, while its cards
     stay hidden;
   - memory facts and runbooks that cite a file changed since their `verified` or `Last run` date.

9. **Report**, leading with the board:

   ```text
   <loop> · <n> concerns · main <sha> · <env> serves <sha> (loop/<loop>, when it runs a loop branch) · … · <date time>
   loop/<loop> @<sha>: not on main; staging serves it, the loop's integration run     (long-session mode only)
   Gaps (n), for the owner to accept or close                                       (once loop/<loop> is on main)
     <loop>/<concern>/C<n>: <why>

   concern        state         evidence                                       next
   job-contract   done          C1 HOLDS rung 5, CI on main @7a1e0c2           —
   queue          merged        staging serves it; C1 HOLDS rung 1; C2 UNPROVEN /loop-prove report-pipeline/queue staging
   worker         contradicted  C2 CONTRADICTS rung 1: p95 41 s, needs ≤ 30 s   /loop-design report-pipeline/worker

   Quiet loops (n), to park or to keep                                              (only when there are any)
     1. <loop> · last moved <date> · parking hides <n> cards and <n> agents' steps · needed by <concerns> · /loop-design <loop> park, or keep
   Needs you (n), most unblocking first
     1. <kind> · <title> · <why> · unblocks <n> · waits on <login> (gate: <key>)
   Agents can start now (n)
     /loop-…
   Drift (n)
     <file> <where>: "<claim>" → <what is actually true> (checked: <command>)
   Record (n), on your yes
     <what would be written, and where>
   ```

   Keep it to one screen. For `/loop-status <loop>/<concern>`, list each fact with the command that produced it.

## Record, on the owner's yes

Offer, never assume. When the owner agrees:

1. **Loop documents** go on a `docs/<loop>-record-<date>` branch, in one PR that changes nothing outside
   `docs/loops/`:
   - a **Shipped** note for each concern (or loop) that is done and has none: what shipped (PRs, environments),
     where it departs from its design, and what was learned;
   - corrections to "Where we are" text the facts contradict, each saying what was wrong and how it was checked.

   Run [scripts/check_loop_pr.sh](scripts/check_loop_pr.sh) `--pr <n>`. If it fails, leave the PR for the owner
   and say why. If it passes, run `gh pr checks <n> --watch` and allow it ten minutes. If it says no checks are
   reported yet, run it again. Do not end the turn before it answers. If every check passed, merge it yourself
   (`LOOP.md` §2.1). Otherwise leave the PR for the owner and say which check failed.
2. **Everything else** goes in a separate PR for the owner to merge: memory facts (use
   [templates/memory-fact.md](templates/memory-fact.md) in `docs/memory/`, update rather than duplicate, delete
   facts proved wrong), runbook traps (via `/loop-runbook`), `LOOP.md` §7 traps, and corrections to READMEs or
   reference docs. Correction commits say so in their subject ("Correct …"), and their body lists each wrong
   claim, the truth, and how it was established.

Record only what no command can re-observe. Never record that something is built, merged, shipped or done.

## Audit

`/loop-status audit` checks the documents outside `docs/loops/`, which generation 1 called reconciling:

1. Extract every claim that can be true or false today: "X is on staging", "the backup job is scheduled",
   "unsigned requests get 403".
2. Check each claim against the strongest source available, and record which: the environment (read-only),
   the main branch, git history, another document (the weakest; flag it).
3. Classify each claim as **true**, **stale**, **wrong**, **ahead** (done but not recorded) or **uncheckable**
   (and what would check it), and flag self-contradictions.
4. List corrections, most consequential first (a future reader would act wrongly on the current text), and apply
   them through the record step.

## Notes

- A deploy that succeeded is not a claim that holds. Shipped and done are different states for that reason.
- If two runs on the same facts ever disagree, the derivation table above is what to fix, not the facts. Fix the
  table first, then `scripts/loop_status.py` to match it, with a fixture case for the row in the same change.
