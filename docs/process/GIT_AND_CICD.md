# Git and CI/CD: how VibeLoop work moves from a branch to staging to production

Status: **proposal** (vibeloop2, 27 Nov 2026, from the owner's request: "nothing deploys directly to staging or main; structured
working; CI/CD must not fail; no unnecessary PRs"). Steps marked **OWNER** need the repo owner; **INFRA** is vibeloop1's area
(CI and deploy files); the rest any session can do through a PR.

## What is wrong today (checked 27 Nov, 11:05 IST)
| Problem | Evidence | Effect |
|---|---|---|
| **GitHub Actions does not run at all** | every job ends in ~3 s with 0 steps; annotation: "The job was not started because recent account payments have failed or your spending limit needs to be increased" | every PR shows CI = failure; nothing is really tested on GitHub; "Deploy staging" fails on every push |
| Staging is deployed by hand over SSH | the CD job never starts, so staging is updated by an SSH fallback after merges | code reaches staging without a green CI run |
| `develop` and `main` are **not protected** | `GET /branches/{develop,main}/protection` → 404 | anyone (or any session) can push or merge without checks |
| `main` is abandoned | `main` = d3582d9 (PR #2, day 1); all work lands in `develop` | there is no production line yet |
| 222 remote branches, 196 already merged | `git branch -r --merged origin/develop` | noise; easy to push to the wrong branch |
| Merged branches are kept | repo setting `delete_branch_on_merge = false` | the pile keeps growing |
| 13 Dependabot PRs open, several are breaking major upgrades | TypeScript 6→7, async-storage 2→3, Expo group, node 24→26, fastapi/sqlalchemy jumps | PR list cluttered; none can merge safely |

## Target flow
**The first line of this picture (task branches) is replaced since 3 Dec 2026:** all work is committed to `Krishna35250`, see rule 1. Releases still go through `develop` and `main`.
```
task/<queue-id>-<slug>-<session>  ──PR──►  develop  ──(CI green, auto)──►  staging server + staging APK
                                                     │
                                         release/<yyyy.mm.dd>  ──PR──►  main  ──(CI green + manual approval)──►  production
hotfix/<slug>  ──PR──►  main  (then merged back into develop)
```
Rules:
1. **One working branch: `Krishna35250`** (owner, 3 Dec 2026). All sessions' work is committed there; nobody creates or pushes another
   branch. This replaces the task branches. Checks on it: `CI`, `Quality`, `Security`, `Code health`, and `Deploy check` when deploy files change.
2. **Nobody pushes to `develop` or `main`.** Both protected: PR required, CI required (Backend tests, Mobile type check,
   Admin build), branch up to date, no force-push, no deletion. Squash merge only; head branch auto-deleted on merge.
3. **Staging deploys only from the `Deploy staging` workflow** after CI is green on `develop`. The SSH fallback is for an
   outage only, run by INFRA, and logged in `vlq log` with the commit sha.
4. **Production deploys only from `main`**, through a `Deploy production` workflow bound to a GitHub *environment* with a
   required reviewer (the owner). Production secrets live only in that environment.
5. **Migrations**: one Alembic head at a time; only the `vlq migration` token holder adds a revision; CI fails on two heads.
6. **Merge order**: `vlq merge-queue`; with protection on, sessions enable GitHub auto-merge instead of waiting.
7. **Dependabot**: weekly, grouped, and **semver-major updates ignored** for Expo/React Native/TypeScript/node images
   (those are planned upgrades, done as their own task with a device test).

## Steps, in order
| # | Step | Who | Blocks |
|---|---|---|---|
| 1 | Fix GitHub billing / raise the Actions spending limit (Settings → Billing & plans) | **OWNER** | everything below |
| 2 | Re-run CI on every open PR; fix real failures (each PR author) | sessions | 3 |
| 3 | Protect `develop` and `main` (required checks above, PR required, no force-push); turn on auto-delete head branches and auto-merge | **OWNER** approves, INFRA applies | — |
| 4 | Delete the 196 branches already merged into `develop` (keep the 23 open-PR heads) | **OWNER** approves, any session | — |
| 5 | Close breaking Dependabot majors with a note; add `ignore: semver-major` rules + groups | INFRA | — |
| 6 | Add `release.yml` (cut `release/*` from `develop`) and `deploy-production.yml` (`main` → environment `production` with owner approval) | INFRA | production go-live |
| 7 | CI check that fails on more than one Alembic head; CI check that fails if a PR targets `main` from anything but `release/*` or `hotfix/*` | INFRA | — |
| 8 | Retire the manual SSH deploy except for documented outages | INFRA | after 1 |

Until step 1 is done, **CI cannot be green on GitHub**. Sessions keep running the same checks locally (private Postgres,
`tsc`, admin build) and must paste the commands + counts in every PR body.
