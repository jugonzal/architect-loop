---
needs: [integrated-state]
touches: [plugin/skills/loop-prove/SKILL.md]
effects: [a plugin release so that sessions can run the independent proof (the owner releases it; gates: release)]
ships-to: main
---
# A concern reaches its loop branch only on a proof its builder did not make

## Done when

- **C1** `loop-prove` has an independent mode for a concern PR based on `loop/<loop>`: an agent that did not write
  the code reruns the PR's local proof, checks that each test fails without the change, reviews the diff, and
  writes its verdict and findings in the PR body in the format `integrated-state` fixes (per D3, D15). Prove: the
  first real loop that opts in (per D14), including one PR whose verdict is not HOLDS or whose review blocks, on
  local.
- **C2** `loop-prove` runs an approved Integration section on staging at the served head of `loop/<loop>`, gives a
  verdict per check, and after the owner's merge commit writes one staging evidence line per covered claim, citing
  that head (per D10, D12). Prove: G2's integration run, with its evidence PR, on staging.

## Design

### Where we are

- Verified (`plugin/skills/loop-prove/SKILL.md` "When it runs", main @4d18e94): proof before a merge goes in the PR
  body, and evidence lines cite only commits on `main`, which D12's merge commit makes true of the branch head.

### Approach

Per D3, D10, D12 and D15. A new "Independent" entry under "When it runs", and a step for the integration run. The
independent prover never edits the branch: a failing proof or a blocking review is a verdict, and fixing it is
`/loop-build`'s.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

## Shipped
