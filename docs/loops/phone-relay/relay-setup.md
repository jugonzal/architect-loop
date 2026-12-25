---
needs: [published-status, answer-orders, relay-page, quiet-checks, phone-relay/D2, phone-relay/D6, phone-relay/D7, phone-relay/D8]
touches: [plugin/skills/loop-relay/SKILL.md, plugin/skills/loop-relay/references/setup.md, docs/adopting.md, README.md, tests/test_relay_setup.py]
effects: [a plugin release that has this skill cut and installed for the proofs (the owner cuts it; gates: release)]
ships-to: main
---
# Anyone can connect the relay to their own Claude account

## Done when

- **C1** `/loop-relay setup` creates the person's private page and their scheduled task at the times
  they choose (per phone-relay/D7), sends a test order through both, and says what it could not check. It asks
  before it creates either. Prove: a setup on a second Claude
  account, from main.
- **C2** Setup leaves the project's repository unchanged, and no file under `plugin/` or `docs/` names a person's
  artifact, path or schedule. Prove: `git status` after a setup, and a test that searches the plugin for artifact
  links, by CI on main.
- **C3** Running setup again finds the existing page and task and repairs them, keeping queued orders. `/loop-relay
  remove` stops the task and says how to delete the page. Prove: setup, setup and remove in turn with one order
  queued, from main.

## Design

### Approach

- Setup runs in a desktop session in the project's folder. It checks that the artifact and scheduled task tools are
  there, that `gh` is signed in and that `LOOP.md` exists, and stops with what is missing.
- It creates the page from the template, private to the person, then the task, offering D7's five times. The task's
  prompt holds the page's identity and says what an order may do. That prompt, on the person's machine, is the only
  place the link between the two is kept (per phone-relay/D2).
- The task must be in Auto mode (per phone-relay/D8). Setup checks how it was saved, and if it is in another mode, says
  how to change it on the task's page.
- It says plainly: the desktop must be awake with the app open, a run uses the person's Claude plan, `LOOP.md` §2.1
  decides whether answers merge by themselves, and iPhone is untried (per `relay-page` D1).
- Running it again finds the task by its name and the page by the identity in the task's prompt, updates both, and
  leaves the orders alone (C3).

Rollback: `/loop-relay remove`. The person deletes the page themselves, since that erases its orders for good.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
