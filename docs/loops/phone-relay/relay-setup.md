---
needs: [published-status, answer-orders, relay-page, phone-relay/D2]
touches: [plugin/skills/loop-relay/SKILL.md, plugin/skills/loop-relay/references/setup.md, docs/adopting.md, README.md, tests/test_relay_setup.py]
effects: [a plugin release that has this skill cut and installed for the proofs (the owner cuts it; gates: release)]
ships-to: main
---
# Anyone can connect the relay to their own Claude account

## Done when

- **C1** `/loop-relay setup` creates the person's private page and their scheduled task, sends a test order through
  both, and says what it could not check. It asks before it creates either. Prove: a setup on a second Claude
  account, from main.
- **C2** Setup leaves the project's repository unchanged, and no file under `plugin/` or `docs/` names a person's
  artifact, path or schedule. Prove: `git status` after a setup, and a test that searches the plugin for artifact
  links, by CI on main.
- **C3** Running setup again finds the existing page and task and repairs them, keeping queued orders. `/loop-relay
  remove` stops the task and says how to delete the page. Prove: setup, setup and remove in turn with one order
  queued, from main.

## Design

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
