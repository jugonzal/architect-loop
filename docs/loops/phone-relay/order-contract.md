---
needs: [phone-relay/D1]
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
  answered, a concern already built, a record already made. Prove: tests with a status document for each case, by CI
  on main.

## Design

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
