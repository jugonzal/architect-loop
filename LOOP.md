# LOOP.md

How the owner and agents work in this repository. Every agent reads this before starting work.
Architect Loop, generation 2. Last reviewed: 2026-10-20 by Juan.

This repository holds the Architect Loop itself and the command center built on it. The skills and the method
docs are in `plugin/` and `docs/`. The command center (a status service, a runner, threads and a mobile app) is
planned in `docs/loops/command-center/`, from [docs/proposals/command-center.md](docs/proposals/command-center.md).
The two live together so that one pull request can change a format, its derivation and the screen that shows
it (command-center/D13).

## 1. Roles

- **Owner:** Juan (jugonzal on GitHub). Sets goals, answers questions, merges code, ships, releases the plugin,
  and holds every gate in §2.
- **Agents:** plan, design, build, prove and record. They build each concern on its own branch, in its own
  worktree, and open pull requests (§6). They never merge code to `main` and never deploy to a shared
  environment, unless §2.1 delegates that specific action. The only code merges §2.1 delegates are into a
  `loop/*` branch, never into `main`.

## 2. Gates: always stop for the owner

An agent that reaches one of these stops, says exactly what it would do and why, and waits for an
explicit yes in the conversation. Each gate has a short key and one holder, by GitHub login: the person an item
that crosses it waits on (command-center/D58, D62). A gate with no holder waits on the loop's owner.

- **Never done by an agent, even after a yes** (the holder performs them), unless listed in §2.1:
  - **Merge** (key: merge; holder: jugonzal): merging to `main`
  - **Deploy** (key: deploy; holder: jugonzal): deploying or promoting to any shared environment
  - **Migration** (key: migration; holder: jugonzal): running migrations against shared data
  - **Release** (key: release; holder: jugonzal): releasing the plugin: bumping the version in
    `plugin/.claude-plugin/plugin.json`, tagging a release, or changing what the marketplace in
    `.claude-plugin/marketplace.json` serves (command-center/D17). A pull request may propose a marketplace change,
    but the owner's merge is the release.
  - **Store** (key: store; holder: jugonzal): submitting a build to the App Store, Google Play, TestFlight or any
    other store or beta channel
- **Done by an agent only after a per-action yes** (approval covers that one action, not the next one of its kind):
  - **Money** (key: money; holder: jugonzal): prices, billing, tax, payment-provider settings
  - **Spending** (key: spending; holder: jugonzal): starting hosted agent sessions or runner workers, or
    provisioning paid cloud resources (databases, push services, hosting), beyond what the owner has already
    approved for the current task. State the expected cost before asking.
  - **Identity** (key: identity; holder: jugonzal): auth providers, roles, admin grants, OAuth/SSO apps, forge
    (GitHub) app permissions
  - **Secrets** (key: secrets; holder: jugonzal): creating, rotating, reading production values
  - **Legal** (key: legal; holder: jugonzal): privacy policy, terms, published pricing, store listings
  - **Infra** (key: infra; holder: jugonzal): DNS, certificates, firewall, cloud IAM
  - **Production data** (key: prod-data; holder: jugonzal): deleting or rewriting production data; expiring user
    content
  - **Send** (key: send; holder: jugonzal): sending anything to real users, including push notifications and
    digests

Changes to the skills under `plugin/skills/` are ordinary concerns, built and reviewed like any code
(command-center/D17). They are not gated, but they must keep the skills standalone (§6).

A concern declares the gates it crosses in its `effects`, so they are visible before any work starts. Each effect
ends with the keys it crosses, as in `the API key rotated (the owner rotates it; gates: secrets)`, and a question
whose answer crosses a gate ends with `(gates: <key>)` (command-center/D58, D64). `/loop-status` sends each item to
its gate's holder.

### 2.1 Delegated actions

Standing permissions the owner grants on purpose. Anything not listed here is not delegated.

| Action | Scope | Granted by, date |
| --- | --- | --- |
| Merge a loop-document PR: its base is `main`, every file it changes is under `docs/loops/`, every commit its new evidence lines cite is already on `main`, and its checks pass. Run loop-status's `scripts/check_loop_pr.sh` from the installed release first (§5); if it fails, leave the PR for the owner | `docs/loops/` only, never a PR that changes anything else | architect-loop default, confirmed by Juan, 2026-10-19; delete this row to revoke |
| Write to a loop branch, for a loop in long-session mode (`mode: long-session`): merge a concern PR whose base is `loop/<loop>` once its checks pass and its body carries the independent verdict lines of long-session/D3, a HOLDS for each of its claims and a review with no blocking finding, both written by an agent in a fresh context that did not write the code; and merge `origin/main` into `loop/<loop>`, resolving conflicts only inside the `touches` of that loop's concerns and stopping for the owner on a conflict in any other path (long-session/D6). If anything is missing, leave the PR or the merge for the owner | `loop/*` branches only; never a PR or a merge into `main` | Juan, 2026-12-15 (long-session/D17); delete this row to revoke |

## 3. Environments

| Environment | Where | Agents may read | Agents may write | Deployed by | Served commit: a command that prints its SHA | Verify with |
| --- | --- | --- | --- | --- | --- | --- |
| local/status | the service `status` in Docker on the machine that runs the harness, built from a clean checkout's HEAD and run against Postgres, the Firestore emulator and the fakes in `scripts/local/fakes/` | yes | yes: the harness costs nothing and crosses no gate | anyone, agents included: `sh scripts/local/up.sh` from a clean checkout of a commit on `origin/main` | `sh scripts/gcp/served.sh http://localhost:8701/version` | `sh scripts/gcp/served.sh http://localhost:8701/version <sha>` |
| local/runner | the service `runner` and each session's job in Docker on the machine that runs the harness, as for `local/status` | yes | yes: the harness costs nothing and crosses no gate | anyone, agents included: `sh scripts/local/up.sh` from a clean checkout of a commit on `origin/main` | `sh scripts/gcp/served.sh http://localhost:8702/version` | `sh scripts/gcp/served.sh http://localhost:8702/version <sha>` |
| local/threads | the service `threads` in Docker on the machine that runs the harness, as for `local/status` | yes | yes: the harness costs nothing and crosses no gate | anyone, agents included: `sh scripts/local/up.sh` from a clean checkout of a commit on `origin/main` | `sh scripts/gcp/served.sh http://localhost:8703/version` | `sh scripts/gcp/served.sh http://localhost:8703/version <sha>` |
| local/notify | the service `notify` in Docker on the machine that runs the harness, as for `local/status` | yes | yes: the harness costs nothing and crosses no gate | anyone, agents included: `sh scripts/local/up.sh` from a clean checkout of a commit on `origin/main` | `sh scripts/gcp/served.sh http://localhost:8704/version` | `sh scripts/gcp/served.sh http://localhost:8704/version <sha>` |
| main | the `main` branch of [jugonzal/architect-loop](https://github.com/jugonzal/architect-loop) | yes | `docs/loops/` only (§2.1) | owner, by merging | `git fetch -q origin && git rev-parse origin/main` | `gh run list --repo jugonzal/architect-loop --commit <sha>` (the `check` workflow) |
| staging/status | Cloud Run service `status`, us-east1, staging's GCP project `loops-512401` | yes | no | owner: `sh scripts/gcp/deploy.sh status staging <sha>` | `sh scripts/gcp/served.sh https://status-665570365697.us-east1.run.app/version` | `sh scripts/gcp/served.sh https://status-665570365697.us-east1.run.app/version <sha>` |
| staging/runner | Cloud Run service `runner`, us-east1, staging's GCP project `loops-512401` | yes | no | owner: `sh scripts/gcp/deploy.sh runner staging <sha>` | `sh scripts/gcp/served.sh https://runner-665570365697.us-east1.run.app/version` | `sh scripts/gcp/served.sh https://runner-665570365697.us-east1.run.app/version <sha>` |
| staging/threads | Cloud Run service `threads`, us-east1, staging's GCP project `loops-512401` | yes | no | owner: `sh scripts/gcp/deploy.sh threads staging <sha>` | `sh scripts/gcp/served.sh https://threads-665570365697.us-east1.run.app/version` | `sh scripts/gcp/served.sh https://threads-665570365697.us-east1.run.app/version <sha>` |
| staging/notify | Cloud Run service `notify`, us-east1, staging's GCP project `loops-512401` | yes | no | owner: `sh scripts/gcp/deploy.sh notify staging <sha>` | `sh scripts/gcp/served.sh https://notify-665570365697.us-east1.run.app/version` | `sh scripts/gcp/served.sh https://notify-665570365697.us-east1.run.app/version <sha>` |
| staging/app-android | EAS builds of profile `preview` in `app/eas.json` for Android, installed as an APK; `preview` extends `staging`, so they use staging's services | yes: the status service's `/apps/preview/android/version` needs no credentials (command-center/D81) | no | owner: from a clean checkout of a commit on `origin/main`, `cd app && eas build --profile preview --platform android`, then install the APK from the build's page | `sh scripts/gcp/served.sh https://status-665570365697.us-east1.run.app/apps/preview/android/version` | `sh scripts/gcp/served.sh https://status-665570365697.us-east1.run.app/apps/preview/android/version <sha>` |
| staging/app-ios | EAS builds of profile `staging` in `app/eas.json` for iOS, installed from TestFlight; they use staging's services | yes: the status service's `/apps/staging/<platform>/version` needs no credentials (command-center/D79) | no | owner: from a clean checkout of a commit on `origin/main`, `cd app && eas build --profile staging --platform ios`, then `eas submit --profile staging --platform ios --latest` | `sh scripts/gcp/served.sh https://status-665570365697.us-east1.run.app/apps/staging/ios/version` | `sh scripts/gcp/served.sh https://status-665570365697.us-east1.run.app/apps/staging/ios/version <sha>` |
| production/status | Cloud Run service `status`, us-east1, production's GCP project | yes | no | owner: `sh scripts/gcp/deploy.sh status production <sha>` | TODO(owner): `sh scripts/gcp/served.sh <URL>`, with the URL `bootstrap.sh production` prints | `sh scripts/gcp/served.sh <URL> <sha>` |
| production/runner | Cloud Run service `runner`, us-east1, production's GCP project | yes | no | owner: `sh scripts/gcp/deploy.sh runner production <sha>` | TODO(owner): `sh scripts/gcp/served.sh <URL>`, with the URL `bootstrap.sh production` prints | `sh scripts/gcp/served.sh <URL> <sha>` |
| production/threads | Cloud Run service `threads`, us-east1, production's GCP project | yes | no | owner: `sh scripts/gcp/deploy.sh threads production <sha>` | TODO(owner): `sh scripts/gcp/served.sh <URL>`, with the URL `bootstrap.sh production` prints | `sh scripts/gcp/served.sh <URL> <sha>` |
| production/notify | Cloud Run service `notify`, us-east1, production's GCP project | yes | no | owner: `sh scripts/gcp/deploy.sh notify production <sha>` | TODO(owner): `sh scripts/gcp/served.sh <URL>`, with the URL `bootstrap.sh production` prints | `sh scripts/gcp/served.sh <URL> <sha>` |
| production/app | EAS builds of profile `production` in `app/eas.json`, installed from TestFlight and Google Play internal testing; they use production's services | TODO(owner): no, until agents can read EAS builds, which needs an Expo login or `EXPO_TOKEN` | no | owner: from a clean checkout of a commit on `origin/main`, `cd app && eas build --profile production --platform all`, then `eas submit --profile production --platform all --latest` | `cd app && eas build:list --build-profile production --status finished --limit 50 --json --non-interactive \| node src/shell/release/served.js production` | the same command, with `<sha>` after `served.js production` |

List environments from lowest to highest: a concern is proven on each one on its way to its `ships-to`.
`/loop-status` runs the served-commit command for every environment agents may read. Without that command it
cannot tell a merged concern from a shipped one, so fill it in first. What an environment serves is what the
command prints, not what a document says.

The `local/<service>` rows are the local harness in `scripts/local/` (command-center/D53): every service in
`services/`, built from a clean checkout's HEAD and run on one machine with its manifest's settings, against
Postgres, the Firestore emulator and fakes of GitHub, the Agent SDK, Cloud Run's job launch and the metadata server.
Every secret it hands a service is made up, and the services and their jobs sit on a Docker network with no route
off the machine, so it costs nothing and crosses no gate, and agents may run it and read it. It proves the wiring,
not GitHub or the SDK. A row reads a commit only while the harness runs on the machine that reads it, and reads as
unknown otherwise, which is true. An evidence line cites `local @<sha>` only for a commit on `main`. The status
service reads these rows as unknown from the cloud (command-center/D56), and `local/notify` reads as unknown until
`services/notify/` exists. Each port is 8700 plus the service's place in `SERVICES` in `scripts/gcp/common.sh`. See
`docs/runbooks/local.md`.

The command center has more than one deployable, so staging and production each have one row per service, named
`<environment>/<service>` after the service's folder in `services/` (command-center/environments). Each
environment is its own GCP project, named in `scripts/gcp/projects.txt` and created by `scripts/gcp/bootstrap.sh`
(§4). A service's served-commit command reads its unauthenticated `/version` at
`https://<service>-<project number>.us-east1.run.app/version`, Cloud Run's URL for it, which is also the URL the
status service reads over HTTP (command-center/D9, D32). A project's number exists only once the owner has run its
bootstrap, which prints each row's command; until then the rows say TODO(owner) and read as unknown. Staging's
rows hold the commands its bootstrap printed on 2026-10-22 (project `loops-512401`, number 665570365697); production's
wait for its bootstrap. A service not deployed yet answers 404 and reads as unknown too, which is true.

Staging's app has one row per platform, `staging/app-android` and `staging/app-ios` (command-center/D79), and
production's has one row, `production/app`, until production's loop splits it the same way. A row reads the EAS build
profile in `app/eas.json` that makes its builds (command-center/D43): `staging/app-android` reads `preview`, an APK
installed directly (command-center/D81), and `staging/app-ios` reads `staging` (command-center/D82). EAS records the commit each build
was made from (its `gitCommitHash`, the `git rev-parse HEAD` where `eas build` ran), and `app/eas.json` sets
`cli.requireCommit`, so EAS refuses to build uncommitted work and that commit describes the build. Build from a
clean checkout of a commit on `origin/main`: a build made anywhere else serves a commit the status service cannot
find. A platform row serves the commit its platform's latest finished build was made from, which the status
service answers at `/apps/<profile>/<platform>/version` with an Expo robot token (`app-served`), so an Android build
alone makes its row readable and a platform with no build reads as unknown on its own row. The `staging` profile's
Android builds, which go to Google Play internal testing, count for no row. The app's concerns ship
to `staging/app-android` (command-center/D80). `production/app`'s command prints the commit that the channel's
latest finished iOS and Android builds were both made from; while they differ, or one platform has no build yet,
it fails. Reading EAS's build list there needs an Expo login or `EXPO_TOKEN`, so agents cannot read that row and it
reads as unknown (TODO(owner)). The latest finished build is taken to be the one testers get, so build a profile
only to submit it.

The plugin is not an environment: a release is a tagged commit on `main` that the owner cuts (§2).

## 4. Commands

| Purpose | Command | Known quirks |
| --- | --- | --- |
| Unit tests | `python3 -m unittest discover -s tests -v` | standard library only; no packages to install |
| Full suite | `sh scripts/check.sh` | validates every skill, checks that the skills stand alone (§6), then runs the unit tests. `CHECK_SKIP_TESTS=1` skips the tests |
| Lint / types | `sh scripts/check.sh` | the same script; there is no separate linter yet |
| Smoke test (end to end, synthetic input) | `sh scripts/local/smoke.sh` | the proof that the whole pipeline works, on the local harness: it brings every service up at HEAD (as `up.sh`), dispatches a `/loop-build` to the local runner and follows it to its end against the fake GitHub and the fake Agent SDK, checks threads, and reads every `local/<service>` row. Needs Docker, git, openssl and python3; refuses a dirty working tree; leaves the harness running, so `/loop-status` can read the local rows. `--no-up` checks what `up.sh` already started. CI runs it in `.github/workflows/local.yml`. See `docs/runbooks/local.md` |
| Run the services locally | `sh scripts/local/up.sh`, and `sh scripts/local/down.sh` to stop them | anyone, agents included (§3's `local/<service>` rows). Builds every service in `services/` at HEAD, so the first run takes minutes; later ones reuse Docker's cache. Each start wipes the local stores |
| CI result for a commit | `gh run list --repo jugonzal/architect-loop --commit <sha>` | |
| Install the skills from a checkout | `sh scripts/install.sh --user`, or `--project <dir>` | copies `plugin/skills/loop-*` |
| Release the plugin | owner only (§2) | |
| Bootstrap an environment | `sh scripts/gcp/bootstrap.sh <staging\|production> --billing-account=<ID> --budget=<amount>` | owner only (§2: spending, cloud IAM). Idempotent: it prints each change, and a second run prints `0 changes`. Needs the project ID in `scripts/gcp/projects.txt`. See `docs/runbooks/deploy.md` |
| Deploy | `sh scripts/gcp/deploy.sh <service> <staging\|production> <sha>` | owner only (§2). To production it deploys only a commit on `origin/main`; to staging it also takes the head of a `loop/*` branch, one loop branch on staging at a time (command-center/D86, long-session/D9). It refuses any other commit, builds that commit (not the working tree) for linux/amd64, and fails unless `/version` then answers it. `probe` deploys `scripts/gcp/probe/`. Roll back by deploying the previous commit. See `docs/runbooks/deploy.md` |
| Verify a deploy | `sh scripts/gcp/served.sh <the row's /version URL> <sha>` | needs no credentials, so agents may run it against any environment they can read. Prints the served commit, and exits 1 if it is not `<sha>` |
| App tests and types | `cd app && npm install --no-package-lock && npm test && npm run typecheck` | the app's own packages, not the root's; Node 20.19.4 or 22. `npm run check:status` fails when `app/src/api/status.gen.ts` no longer matches the status schema, and `npm run generate:status` rewrites it. CI runs these in `.github/workflows/app.yml` |
| Build and submit the app | `cd app && eas build --profile <staging\|production> --platform all`, then `eas submit --profile <staging\|production> --platform all --latest` | owner only (§2: store and beta submissions; it needs the Expo account). Build from a clean checkout of a commit on `origin/main`: `cli.requireCommit` refuses uncommitted work. A store build cannot be recalled: roll back by building and submitting the previous commit |

## 5. Where things live

- **Loops:** `docs/loops/<loop>/README.md`, plus one `<concern>.md` per concern. The loop skills track every
  folder here.
- **Proposals:** `docs/proposals/`, for people: free-form proposals and RFCs, generation 1 history, and loops
  that were abandoned or deprecated. Moving a loop here stops tracking it. The loop skills do not track this folder.
  `concerns-as-functions.md` is the proposal behind generation 2, and `command-center.md` is the founding proposal
  of the `command-center` loop.
- **Skills (source):** `plugin/skills/`, packaged with `plugin/.claude-plugin/plugin.json`. The marketplace serves
  `./plugin`, so installs ship nothing else (command-center/D16).
- **Skills (installed, to drive work):** an installed release, never the working tree (§7). Install it with
  `/plugin install architect-loop@architect-loop`, or `sh scripts/install.sh --user` from a checkout of a release
  tag.
- **Method docs:** `README.md` and `docs/*.md` (method, patterns, failure modes, adopting, upgrading).
- **Runbooks:** `docs/runbooks/<topic>.md`, corrected after every real run.
- **Environments:** `scripts/gcp/` creates the GCP projects and deploys to them, and `docs/runbooks/deploy.md`
  says how. The owner runs both (§2).
- **Memory:** `docs/memory/<slug>.md`, shared by every person and agent tool. (Use an agent's private memory
  only for personal preferences; project facts go here.)
- **Command center code:** `services/` and `app/`, once their concerns are built. Nothing in `plugin/` may refer
  to them (§6).
- **Worktrees:** the agent tool's own worktree isolation, or `../architect-loop-<concern>` beside the main checkout
  (inferred)

## 6. Conventions

- **The skills stand alone** (command-center/D14). Nothing under `plugin/` reads, calls or assumes the app or
  the services. The app and the services read only what the skills write to the repository. A loop always runs
  from a terminal with nothing else installed. `scripts/check.sh` fails on any reference to `app/` or
  `services/` under `plugin/`.
- **Branches.** A concern is built on `<loop>/<concern>`, in its own worktree, from an up-to-date `main`.
  Loop-document changes go on `docs/<loop>-<topic>`. Other work uses `feat/`, `fix/`, `perf/`, `chore/`, `docs/`.
- **Loop branches.** A loop in long-session mode (`mode: long-session` in its README's front matter) has one
  branch, `loop/<loop>`, cut from `main`. Its concern branches are cut from `loop/<loop>` and their PRs target it,
  and agents merge into it only as §2.1 allows (long-session/D2, D17). `loop/<loop>` reaches `main` only through
  the owner's merge with a merge commit, never a squash or a rebase, so the commits staging proved, and their
  `Concern:` trailers, become ancestors of `main` (long-session/D12).
- **Code and loop documents never share a pull request.** A code PR never changes `docs/loops/`. A
  loop-document PR changes nothing else, and only records what is already on `main`.
- **Concern trailer.** Every commit for a concern ends with `Concern: <loop>/<concern>`, and so does its PR body.
  That is how status finds the work.
- **Commit subjects** state the outcome as a sentence in the imperative, readable in a changelog:
  "Stop retrying failed uploads forever", not "upload fix".
- **Commit bodies** carry the reasoning and the evidence: what was wrong, how it was measured or
  reproduced, what was ruled out. A correction says what the earlier text or commit got wrong.
- **PR bodies** cite the concern, say how the change was proven before the merge, list its declared effects,
  and list what is still to prove and where.
- **Numbering.** In a loop's README: goals `G#`, shared decisions `D#`, questions `Q#`. In a concern: claims
  `C#`, decisions `D#`, questions `Q#`. From outside their file they are written `<loop>/D3` or
  `<loop>/<concern>/C2`. Numbers are never reused or renumbered, and superseded rows are struck through with a
  pointer to their replacement.
- **Evidence lines** are appended to the file whose claim they prove, never edited:
  `- YYYY-MM-DD · C1 · HOLDS · rung 1 · staging @<sha> · <evidence>`, or
  `- YYYY-MM-DD · ship · verified · staging @<sha> · <checks>`. Every line about a `C#` or `G#`, and every
  `ship` line, cites a commit already on `main`. Only a spike's answer (`Q#`) may cite a branch.
- **No status lines.** Nothing under `docs/loops/` records whether something is claimed, built, merged,
  shipped or done. `/loop-status` derives it from git, pull requests, environments and evidence, every time.

## 7. Project traps

Facts that cost real time and would cost it again. Date each one.

- 2026-10-20: Drive work with an installed release of the skills, never with `plugin/skills/` in the working
  tree you are editing. A session that loads the skills it is changing follows half-edited instructions, and its
  evidence no longer says which version of the method produced it (command-center/D17).
- 2026-10-20: `python3 -m unittest` runs `tests/test_layout.py`, which runs `scripts/check.sh`, which runs the
  unit tests. The test sets `CHECK_SKIP_TESTS=1` to break that loop. A new test that calls `check.sh` must do the
  same, or the suite recurses until it is killed. It cost a hung run while this layout was built.
