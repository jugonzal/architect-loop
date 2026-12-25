---
owner: jugonzal
members: []
---
# The board shows only loops that are alive, and never calls finished work unbuilt

**Intent.** An owner's board fills up with loops that stopped moving. Their cards crowd out the ones that matter, and
nothing ever asks whether to go on with them. On a project with more than 300 pull requests, the board also forgets the
oldest ones and offers finished work to be built again. This loop makes the board ask about each quiet loop once, and
makes it read every pull request. Why now: a real project has reached both, and an agent was sent to build a concern
that had been live for weeks.

**Non-goals.**
- Parking anything without the owner's yes (per D1).
- Deleting loops, or moving them out of `docs/loops/`.
- The hosted status service, which has its own copy of the 300 limit (per D5).

## Goals

- **G1** On a real project with more than 300 pull requests, no concern whose work is on main shows as ready or
  building. Prove: the board compared with every merged pull request of that project, on main.
- **G2** On a real project, every loop that has not moved for 4 weeks is offered to its owner, and each one they answer
  is parked or kept as they said. Prove: the board before and after the owner's answers, on main.

A project of the owner's may serve as the proof, left unnamed, as `phone-relay/published-status` D1 allows there.

## Relations

- **command-center**: relates. Its `status-derivation` and `owner-queue` built the script and the queue that this loop
  changes. The app reads the same status document, so a new field there is optional and old readers ignore it.
- **phone-relay**: relates. Its `quiet-loops-on-phone` puts this loop's offers on the owner's phone. Nothing here waits
  for it.
- **long-session**: relates. A loop branch in use counts as movement.

## Where we are

- Verified (`loop_status.py` on main @28aafb1): the script reads the newest 300 pull requests (`PR_LIMIT`), and any
  number a concern's `prs` names. An older one that a concern does not name is invisible, with nothing to say so. If
  none of its commits carries the trailer either, the concern derives as ready, or as building while its branch exists.
- Verified (another project of the owner's, 2026-12-25, so this cannot be checked from this repository): it has more
  than twice that many pull requests. Three concerns showed as unbuilt that production already served. An unattended
  relay check was given one of them to build, and stopped when it found the work on main.
- Verified (the same script): only a decision parks a loop (`parked: D<n>` in its README). A parked loop gives no queue
  items, no agent's steps and no drift lines about its concerns, and a contradiction in it stops showing.
- Verified (the same project and day, by adding `parked` to the gathered facts and deriving again): 7 of its 19 loops
  had not moved for 4 weeks, and none was parked. Parking those 7 would halve the owner's queue and take away a fifth
  of the agents' steps, and it would change no state in any other loop.
- Verified (the same facts): quiet does not mean abandoned. In 3 of the 7, every concern's work is live and only proofs
  are missing, and other loops build on them. In 2, a claim is contradicted.

## Shared decisions

| # | Decision | Decided by, date | Notes |
| --- | --- | --- | --- |
| D1 | The board offers to park a quiet loop, and only the owner's yes parks it. Each offer is one card, Park or Keep. It says what would be hidden and which other loops need it. On Park, an agent records the decision and parks the loop. Keep starts the 4 weeks again. | Juan, 2026-12-25 | Closes Q1 |
| D2 | A loop is quiet after 4 weeks without movement: no merged work, evidence, decision or design change. | Juan, 2026-12-25 | Closes Q2 |
| D3 | A quiet loop whose work is all live is offered to be closed out. Its card says so and lists the claims that were never proven. On yes, the owner accepts those gaps, which stay written down, and the loop is parked. Other loops can still build on it. | Juan, 2026-12-25 | Closes Q3 |
| D4 | The board reads every pull request. The older ones are read briefly, and in full only where they name a concern. This is its own concern. | Juan, 2026-12-25 | Closes Q4 |
| D5 | The hosted status service keeps its own limit of 300 for now. | Juan, 2026-12-25 | Closes Q5. A known gap: the app's board starts to lose old work once this repository passes 300 pull requests. It had 207 on 2026-12-25 |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |
| ~~Q1~~ | ~~Who parks a loop that looks abandoned?~~ → D1 | | |
| ~~Q2~~ | ~~How long without movement before a loop is quiet?~~ → D2 | | |
| ~~Q3~~ | ~~How is a quiet loop treated when all its work is live and only proofs are missing?~~ → D3 | | |
| ~~Q4~~ | ~~Should the board read pull requests older than the newest 300?~~ → D4 | | |
| ~~Q5~~ | ~~Should the hosted status service lose its limit too?~~ → D5 | | |

**Q1 options**
- **Offer it, and the owner says yes**: one decision for each quiet loop, and nothing leaves the board unseen. (recommended)
- **Park automatically**: the least attention, but a live contradiction can leave the owner's view.
- **Only fold it away**: no decision, but agents could still be offered its work.

**Q2 options**
- **4 weeks**: about half the owner's cards on the project measured. (recommended)
- **3 weeks**: also catches loops the owner may still see as current.
- **6 weeks**: catches fewer loops, which hold few of the owner's cards.

**Q3 options**
- **Offer to close it out**: the unproven claims are listed and accepted. (recommended)
- **Same as any quiet loop**: simpler, but it looks like dropping unfinished work.
- **Never offer it**: it stays on the board until it is proven.

**Q4 options**
- **Read them all, briefly**: finds every link, for about 1 second more for each 100. (recommended)
- **Look up by branch name**: faster, but misses those that name their concern only in the description.
- **Keep 300, and warn**: someone must add each number by hand.

**Q5 options**
- **Yes, as another concern**: the terminal and the app keep the same answer, after a staging deploy. (recommended)
- **Not now**: a known gap until this repository passes 300.

## Evidence

## Shipped
