# Staging release, 6 Dec 2026

Branch `Krishna35250`. Built on joined-c1 `6523865db`, which already contains everything pushed before (`02ab888d5`) and `origin/main` (`210783bdd`). This file is the only commit on top, and it carries no [skip ci], so GitHub's checks run on the pull request (owner's choice, 5 Dec: "Nightly + every push").

Staging only. Production is not authorized.

## What it is

The released app joined with our work. It brings the staff protections, the fixes for under-18s, the private-chat PIN, the export and leaving checks, the SMS guard (no paid SMS outside production), the staging deploy preflight (key checks and a safe post-upgrade step), the CI changes, and the release fixes found by the full run. New features stay OFF behind their admin switches.

## Evidence

| Check | Commit | Result |
|---|---|---|
| Server, full run (12 parts) | `b094adaad` | 9,393 passed, 30 failed |
| Server, the 30 failures rerun after the fixes | `ba350edba`, `8d6200ff5`, `6523865db` | 377/0, 34/0 and 907/0 |
| CI jobs run locally (tab vibeloop9) | `b094adaad`, fixes up to `f7fb3541c` | all pass; see `.coord/CI_LOCAL_PRECHECK_b094adaad.md` |
| Web end-to-end (bg vibeloop9) | `f7fb3541c` | 7 of 7 |
| App tests | `34634ddc6`, `b38fed879` | mobile 2,568/0, admin 108/0, web 199/0, website 70/0, all type checks clean |

Of the 30 full-run failures:
- 4 were the quick test reset (the database-speed check). With the normal reset they pass.
- 1 was load (the settings lock); it passes with the normal reset.
- 25 were real and are fixed. Every fix had a second reader, and changed test expectations are in `.coord/CHANGED_EXPECTATIONS.md`.
- Since `b094adaad`, only these changed: tests, CI files, and one server line (an own-report refusal is now logged once). Every touched test file, and every file importing the changed module, passed on `6523865db`.

## Before and after the staging deploy

Do these steps before or after the deploy, as noted (details in RELEASE_NOTES_deploy_steps):

1. Before: set PII_INDEX_KEY, MEDIA_LINK_KEY and HMAC_ROOT_KEY on the server. All three must be different; the preflight checks this.
2. During: take a backup, run the migrations, then run `python -m app.post_upgrade`. It sets convs.last_at and keeps Game Rewards and pay-per-lead OFF, and it's safe to run again.
3. After: check that no account still has the old demo password.
4. A new APK is needed: allowBackup false, and the build needs a cleared Metro cache.
5. Release the new app only with this joined version. The private-chat PIN screens are in it.
