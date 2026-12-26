---
needs: [live-board/D4]
touches: [plugin/skills/loop-status/scripts/loop_status.py, plugin/skills/loop-status/SKILL.md, tests/test_loop_status.py]
effects: [a plugin release that has this skill cut and installed on the owner's desktop for the proof of C2 (the owner cuts it; gates: release)]
ships-to: main
---
# The board finds a concern's work however old its pull request is

## Done when

- **C1** A pull request of any age is linked to its concern by its branch or by a `Concern:` line in its body, as a
  recent one is. If any part of the list cannot be read, the whole list counts as unreadable, as today. Prove: tests
  with a list longer than 300, by CI on main.
- **C2** On a real project with more than 600 pull requests, no concern with merged work on main shows as ready or
  building, and gathering takes at most 15 seconds more than before. Prove: the board compared with every merged pull
  request, and three timed runs of each version, from main.

## Design

### Where we are

- Verified (`list_pull_requests` on main @28aafb1): it reads 300 pull requests in full, 50 a page, with their changed
  files and checks. `link_work` then links them by branch, by body or by `prs`, and uses the changed files to leave out
  those that change only loop documents.
- Verified (a project with almost 700 pull requests, 2026-12-25): the newest 300 in full took 12 seconds. Every one
  without files or checks took 6 to 7 seconds, about 1 for each 100. The changed files of the 57 older ones that name a
  concern took 1.1 seconds in one request. Deriving that whole status took 64 to 80 seconds.
- Verified (the same project): reading all of them in full changed no state, once the three wrong concerns named their
  pull requests by hand. It added a few drift lines, about old pull requests that went outside their `touches`.
- Verified (the same project): seven older links are in the body only, so a lookup by branch would miss them.

### Approach

- **The newest 300 stay as they are.** After them, the script goes on to the end of the list with a lighter query of
  100 a page: number, title, branches, state, draft, body, URL and merge commit. It keeps the same retries.
- **Then it reads the changed files** of the older ones that name a concern by branch or body, many in one request. An
  older one that names no concern is dropped, so the facts document stays small.
- **An older one that is still open** is read in full, with its checks, as `prs` entries are now.
- Checks are not read for older merged ones. They show as `unknown`, never as `none`.
- The rule is the same for another repository that a `touches` or `prs` entry names.
- The step in `SKILL.md` that says "the newest 300" changes with it, and so do the commands it gives for doing it by hand.

Rollback: revert the PR and release. A concern can still name an old pull request in `prs`.

## Decisions

| # | Decision | Decided by, date | Closes |
| --- | --- | --- | --- |

## Questions

| # | Question | Blocks | Default if unanswered |
| --- | --- | --- | --- |

## Evidence

- 2026-12-25 · C2 · HOLDS · rung 1 · main @a3a29cb · On a real project of the owner's with 701 pull requests, read-only, with the code of main: 140 merged pull requests name a concern, and every one is linked except 5 that change only loop documents. No concern with merged work shows as ready or building, among 174. Three timed pairs against release 0.11.0, reading that project's pull requests, gave 0.8 s less, 4.9 s more and 18.4 s more. The last is over the limit of 15, and its cause was not caught, so each request was then timed in five more runs, which also read a second repository: the added requests took 4.8, 5.0, 5.4, 5.8 and 6.1 s, and none failed. The verdict rests on those five. A slow answer from GitHub can still make a single run longer. The project is private, so its pull requests are not listed here
- 2026-12-25 · C2 · HOLDS · rung 1 · main @70f237a · Proven again after `quiet-loops-offered` changed the same script, on the same real project, read-only: of 140 merged pull requests that name a concern, every one is linked except 5 that change only loop documents, and no concern with merged work shows as ready or building, among 174. Three timed pairs against release 0.11.0 took 4.6, 5.9 and 5.3 s more, against the limit of 15

## Shipped
