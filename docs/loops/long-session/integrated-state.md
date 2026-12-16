---
needs: [command-center/D50]
touches: [docs/method.md, plugin/skills/loop-status/scripts/status.schema.json, tests/test_status_schema.py, tests/fixtures/status/, app/src/api/status.gen.ts, plugin/skills/loop-plan/templates/loop.md]
effects: [a plugin release so that terminals and agents read the new formats (the owner releases it; gates: release)]
ships-to: main
---
# Every reader of a loop agrees on what work on a loop branch means

## Done when

- **C1** `docs/method.md` defines long-session mode (per D1, D2), the concern state `integrated` (its PR merged into
  `loop/<loop>` with an independent HOLDS in its body, and none of its work on `main`) and its place in the state
  table just above `building`, and the rule of D4 for a `needs` inside the loop. `status.schema.json` accepts an
  optional loop-level `session` verdict: `continue`, or `stop` with its reasons, plus the concerns parked at a gate
  (per D5, D15). The state enum is `status-reads-loop-branch`'s to change (per D19). Prove: schema fixture tests
  with each session verdict, one without it, and a malformed one, in CI on main.
- **C2** `docs/method.md` and the loop template define the README's `mode:` front matter, the Integration section
  (one row per check: the claims it covers as `<concern>/C<n>`, how it is proven, and the decision that approved
  it, per D8, D10), and the independent verdict line a concern PR's body carries (per D3, D15). Prove: the
  template passes `scripts/questions.py` and `sh scripts/check.sh`, in CI on main.
- **C3** The app's generated status types match the schema. Prove: `npm run check:status` in
  `.github/workflows/app.yml`, in CI on main.

## Design

### Where we are

- Verified (`status.schema.json` line 78, main @4d18e94): the state enum has no `integrated`.
- Verified (a probe on main @9e82760, 2026-12-16): adding `integrated` to the enum fails the app's typecheck in
  `app/src/features/loops/board.ts` and `look.ts`, which list every state on purpose, and fails
  `tests/test_status_schema.py`'s check that the enum equals `loop-status`'s table. Hence D19.
- Verified (`loop_status.py` `proof_section`, main @4d18e94): status already reads a PR body's "How it was proven
  before the merge" section, so the independent verdict can live beside it in the same body.
- Verified (`app/package.json`, `.github/workflows/app.yml`): `npm run check:status` fails when the generated types
  drift from the schema.

### Approach

Per D1, D2, D3, D4, D5, D8, D10 and D15. This is the contract concern: it changes formats and prose, not
derivation. The independent verdict line follows the pre-merge line of `loop-prove` with a marker, for example
`Independent C1: HOLDS (rung 3, local, @<branch-sha>) · review: no blocking finding`, and one
`Independent review:` line for the diff. The Integration section is a table with columns check, covers, prove and
approved by (`D#`). The session verdict sits on the loop in the status document. Regenerate
`app/src/api/status.gen.ts` with `npm run generate:status`.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
