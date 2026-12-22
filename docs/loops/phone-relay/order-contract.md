---
needs: [phone-relay/D1, phone-relay/D6]
touches: [plugin/skills/loop-relay/SKILL.md, plugin/skills/loop-relay/scripts/orders.py, plugin/skills/loop-relay/scripts/relay.schema.json, tests/test_relay_orders.py, tests/fixtures/relay/]
effects: []
ships-to: main
---
# The page and the desktop share one checked format for status and orders

## Done when

- **C1** Each kind of order (answer, design, build, prove, record, ship brief) turns into exactly one skill command,
  built from its kind, target and choice. An unknown kind, an unknown target, or a kind that merges or deploys is
  refused with a reason. Prove: tests with one fixture for each kind and each refusal, by CI on main.
- **C2** The owner's note reaches the skill marked as the owner's words and cannot change which command runs.
  Prove: tests with notes that hold slash commands, shell syntax and line breaks, by CI on main.
- **C3** An order that a fresh status document no longer supports is refused as out of date: a question already
  answered, a concern already built, a record already made. When the fact it needs is `unknown`, the order
  stays queued. Prove: tests with a status document for each case, by CI on main.

## Design

### Approach

- **One store per project** (per phone-relay/D6), with three collections: `status` (what `published-status` writes),
  `orders` (one document for each order) and `runs` (the latest check-in, plus a short history).
- **An order** holds its kind, its target, its choice, the owner's note, when it was queued, its state and its
  result. The page never stores a command. `orders.py` checks the order against `relay.schema.json` and against a
  fresh status document, then prints the command from a fixed table (C1, C3).
- **States:** queued, taken, done, stopped, interrupted, out of date and cancelled. Each of a
  run's changes names the version it read, so storage refuses the second of two runs. The page's own writes cannot
  name a version, so the page never changes an order after saving it. A cancel is a separate document that a run
  checks right before it takes the order.
- **The note** is passed in a marked block after the command, as the owner's words (C2).
- **Refused kinds:** merge, deploy, migration, release and store submission have no entry in the table.
- `SKILL.md` starts here with the order of a check: publish, take orders, publish again. It names the reference file
  of each step, which the concern that owns the step writes.

Rollback: revert the PR. Nothing else reads the format until a page exists.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
