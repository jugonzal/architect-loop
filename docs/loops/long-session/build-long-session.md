---
needs: [integrated-state]
touches: [plugin/skills/loop-build/SKILL.md, plugin/skills/loop-build/templates/]
effects: [a plugin release so that sessions can run the mode (the owner releases it; gates: release)]
ships-to: main
---
# A long session builds a loop's concerns until only a decision can unblock it

## Done when

- **C1** `/loop-build <loop> --long` builds every ready concern of a loop in long-session mode, one worktree each,
  with branches cut from `loop/<loop>` and PRs based on it (per D2). It merges each PR into `loop/<loop>` only
  after the independent proof and review of D3, then recomputes status and starts what became ready. Prove: G1's
  local run on a fixture loop, with the transcript and the loop branch's history, on local.
- **C2** The session stops only at the conditions of D5: an open design question, or a CONTRADICTS against a
  shared decision, which stops the loop. A concern whose next step crosses a gate is parked in its holder's queue
  while the others go on. Prove: three local runs on the fixture loop, with an open question, a contradicted
  shared decision and a gated effect injected, each stopping or parking as D5 says, on local.
- **C3** When `main` moves, the session merges it into `loop/<loop>`, resolves conflicts inside the loop's
  `touches`, and stops for the owner on any other conflict (per D6). Prove: two local runs on the fixture loop,
  with a conflicting commit on `main` inside and outside its `touches`, on local.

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
