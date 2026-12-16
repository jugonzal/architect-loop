---
needs: [command-center/D50]
touches: [docs/method.md, plugin/skills/loop-status/scripts/status.schema.json, tests/test_status_schema.py, tests/fixtures/status/, app/src/api/status.gen.ts, plugin/skills/loop-plan/templates/loop.md]
effects: [a plugin release so that terminals and agents read the new state and front matter (the owner releases it; gates: release)]
ships-to: main
---
# Every reader of a loop agrees on what work on a loop branch means

## Done when

- **C1** `docs/method.md` defines long-session mode (per D1, D2), a concern state `integrated` (its work is on
  `loop/<loop>` with the independent HOLDS of D3, and not on `main`), where it sits in the state table, and the
  rule of D4 for a `needs` inside the loop, and `status.schema.json` accepts `integrated`. Prove: schema fixture
  tests with an `integrated` concern and with an unknown state, in CI on main.
- **C2** `docs/method.md` and the loop template define the README's `mode:` front matter and the format of its
  Integration section (per D8, D10): one row per check, the claims it covers as `<concern>/C<n>`, how it is
  proven, and the decision that approved it. Prove: the template parses with loop-status's
  `scripts/questions.py` and a fixture Integration section is read back check by check by a unit test, in CI on
  main.
- **C3** The app's generated status types match the schema with the new state. Prove: `npm run check:status` in
  `.github/workflows/app.yml`, in CI on main.

## Design

### Where we are

### Options

### Approach

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
