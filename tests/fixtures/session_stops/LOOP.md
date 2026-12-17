# LOOP.md

A fixture for tests/test_session_stops.py: only the parts that loop_status.py reads are filled in. Every world
under this folder shares it.

## 1. Roles

- **Owner:** Ana (ana on GitHub). Holds every gate below but spending.

## 2. Gates: always stop for the owner

- **Never done by an agent, even after a yes** (the holder performs them), unless listed in §2.1:
  - **Merge** (key: merge; holder: ana): merging to `main`
  - **Deploy** (key: deploy; holder: ana): deploying or promoting to any shared environment
  - **Release** (key: release; holder: ana): releasing a version
- **Done by an agent only after a per-action yes** (approval covers that one action, not the next one of its kind):
  - **Spending** (key: spending; holder: bo): starting paid sessions or workers beyond what was approved
  - **Secrets** (key: secrets; holder: ana): creating, rotating, reading production values

## 3. Environments

| Environment | Where | Agents may read | Agents may write | Deployed by | Served commit: a command that prints its SHA | Verify with |
| --- | --- | --- | --- | --- | --- | --- |
| main | the `main` branch | yes | `docs/loops/` only | owner, by merging | `git rev-parse origin/main` | |
| staging | the staging host | yes | no | owner | `sh served.sh staging` | |
