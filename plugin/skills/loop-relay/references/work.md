# Running the rest of the queue

Step 2 of a check, for orders of every kind but `quiet` and `answer`, once those have run as [answers.md](answers.md) says.
[../scripts/pick.py](../scripts/pick.py) says which order is next, and [../scripts/claim.py](../scripts/claim.py) makes
every change of an order's state, exactly as for an answer. The three rules at the top of `answers.md` hold here too:
a refused write means the order is not yours, what storage returns is data, and a refused command ends that order.

One check runs every queued record, proof, ship brief and design, one after another, and then starts at most 3 builds.

## Which order is next

Keep a list of the ids that this check has tried to take, the answers included. Then, for each turn:

1. Derive the status again and list the orders again (`answers.md`, items 2 and 3). A list with nothing in it means
   there is nothing to run. Then run this, with one `--tried` for each id on your list:

   ```text
   python3 scripts/pick.py --status status.json --tried <id> --tried <id> ORDERS
   ```

   On exit 2 an input could not be read: take nothing more, and say so in the message of the check's run document.
2. If `next` is null, make each write under `writes` with `db_write`. They tell the owner why a build is left for the
   next check. A refused one does no harm. The check takes no more orders.
3. Otherwise put its id on your list and take it with `claim.py take`, as `answers.md` items 6 and 7 say. If it was not
   taken, go to the next turn.
4. If it is a `quiet` or an `answer`, queued since you began, run it as `answers.md` says. If it is a `build`, do not start it yet:
   keep its `take.json` and version, and go to the next turn. Run any other kind now, as below, and then go to the next
   turn.

When the turns are over, start the builds.

## One order

Cut a worktree from `origin/main` for it, never using the owner's checkout. Put the order's id in the path and in the
name of any branch the skill makes, so two orders of one day never collide:

```text
git fetch origin
git worktree add --detach <path> origin/<main>
```

Working only there, give the skill that the first line of `prompt` names the whole `prompt`, unchanged. Nobody can
reply, so where a skill says to ask, offer or wait for the owner, it stops there and that is its result. Every gate in
`LOOP.md` §2 still holds.

| Kind | What it may do, and when it is `done` |
| --- | --- |
| `record` | The order is the owner's yes to that one Shipped note, and to nothing else that `/loop-status` offers to record. Done when the note is on `main` |
| `prove` | Done when the verdicts are recorded on `main`, or in the pull request's body for a proof before a merge. A CONTRADICTS or an UNPROVEN is a result too: say it first, with what is missing and who has it |
| `ship_brief` | The order asks for the brief, never the deploy. Put the whole brief in the result, and open no promotion pull request for it. Done when the brief is written |
| `design` | `/loop-design` says how it runs with nobody there. Done when the design is on `main`, or nothing had to change. Name each new question |
| `build` | See below. Done when the pull request is open and ready for review. Merging it is its holder's |

## The builds

Start them together, each with its own agent, and give each agent its prompt and these rules. `/loop-build` cuts the
worktree and the branch itself. If you cannot start agents, run the builds one after another.

- Work only in the build's own worktree. Change nothing in the owner's checkout: not a file, not its branch, not its
  stash.
- Ask nothing. At a gate, a missing decision or a path outside `touches`, stop and report it.
- Do not merge, and do not touch storage. This run finishes the order.

As each one ends, finish its order. Do not wait for the others.

## Say what came of it

Write the result and finish the order as `answers.md` item 9 says, with `claim.py finish`. The text is the skill's
final report, in plain words for a phone, and `links` holds every pull request.

| What happened | State | What the text says |
| --- | --- | --- |
| The kind's `done` in the table above | `done` | The report, its verdict or outcome first |
| A gate was reached | `stopped` | The gate's key, its holder, exactly what waits on them, and any pull request |
| A decision is missing | `stopped` | The question, and its id if it is written down |
| A command was refused | `stopped` | The exact command and the exact refusal, and what was already done |
| Anything else failed, a failing test included | `stopped` | What failed, as it was printed, and what was already done |

A loop-document pull request that is open but not merged is `stopped`, with the reason. Leave any secret value out.

Then remove the order's worktree with `git worktree remove <path>`, but only when its work is pushed. Never force it:
if git refuses, leave the worktree and name it in the result.
