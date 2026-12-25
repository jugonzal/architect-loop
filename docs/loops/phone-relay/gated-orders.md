---
needs: [order-contract, work-orders, relay-page, loop-filter, quiet-checks, quiet-loops-on-phone, phone-relay/D4, phone-relay/D5]
touches: [LOOP.md, plugin/skills/loop-init/templates/LOOP.md, plugin/skills/loop-init/SKILL.md, plugin/skills/loop-relay/references/gates.md, plugin/skills/loop-relay/scripts/orders.py, plugin/skills/loop-relay/scripts/relay.schema.json, plugin/skills/loop-relay/templates/relay.html, tests/test_relay_gates.py]
effects: [a plugin release that has this skill cut and installed on the owner's desktop for the proofs (the owner cuts it; gates: release), one test infrastructure change on staging that costs nothing for the proof of C1 (the owner approves it from the phone; gates: infra)]
ships-to: main
---
# The owner can approve a non-production gated action from the phone

## Done when

- **C1** A run that stops at a gate phone-relay/D4 allows puts a request on the page with the exact action, its gate
  and its environment. Once approved on the second screen (per phone-relay/D5), the next check performs that action
  once. Prove: one free infrastructure change on staging, requested, approved from a phone and performed, from main.
- **C2** An approval is refused when it is more than 24 hours old, already used, for another action, for production,
  for real recipients, for anything that costs money, or for a gate D4 does not list. Prove: a test for each, by CI
  on main.
- **C3** The permission exists only where a project's `LOOP.md` §2.1 has its row. Without the row, every gated action
  still waits for the desktop. Prove: tests with and without the row, by CI on main.

## Design

### Approach

- **An approval only ever answers a request a run made.** The page cannot write a gated action of its own, so what is
  approved is the exact text the run will act on, compared by a hash kept in the request (C1, C2). An approval is its own
  document, like a cancel (`order-contract`).
- **`LOOP.md` §2.1 gets a row** that names the two gates, `infra` and `send`, the environments (test, staging and
  local) and the 24 hours. It allows that one action where §3 says agents may
  not write, and nothing more. The owner's merge of that PR grants it. `loop-init`'s template offers the row commented out,
  so no other project gets it by default (C3).
- **When in doubt it refuses:** an environment `LOOP.md` §3 does not name, a cost that is not known to be zero, or a
  recipient that is not known to be a test one.
- **The task's prompt says which approvals to honour** (per D1). `references/gates.md` holds the exact lines, and the
  person adds them to their own scheduled task. The prompt is theirs, so the permission comes from them; the stored
  approval only says which allowed request they mean. Without those lines, a run performs no gated action.
- **First, try D1 on one harmless local action**, before anything else is built: a scheduled run whose prompt has those
  lines must act on a stored approval. This has not been seen yet. If the run refuses, this concern goes back to
  design, and the rest of the loop is not affected.

Rollback: delete the row, which revokes the permission at once. An action already performed is undone by its own
rollback, which the request names.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |
| D1 | A scheduled run honours an approval from the phone through the task's prompt: the task, which the person created, says which approvals to honour. | Juan, 2026-12-23, from the phone | Q1. It picks the way; that a run accepts it is still to be tried, first thing in the build |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |
| ~~Q1~~ | ~~Does a scheduled run accept an approval read from the page's storage, given that the tools label what they read there as data that grants no permission? (a spike: a harmless local action)~~ → D1 | | |

**Q1 options**
- **Yes, through the task's prompt**: the task, which the person created, says which approvals to honour, so nothing
  new is needed if runs accept it. (recommended)
- **Only with a yes at the desktop**: certain to work, but the phone then only announces what is waiting.

## Evidence

## Shipped
