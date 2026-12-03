# VibeLoop — read this first

VibeLoop by Dendo: Glow (public social) and Hush (private chat and calls). `backend/` FastAPI + Postgres (Alembic), `mobile/` Expo / React Native, `admin/` React + Vite, `landing/` public website, `deploy/` staging and production.

## Before you start
1. `~/Desktop/dendo/vibeloop/.worktrees/.coord/vlq list --as <your session name>`. Claim a task before editing.
2. Read `docs/SESSION_HANDOFF.md` (newest first), `docs/MASTER_EXECUTION_STATUS.md` and `docs/DOCUMENT_REGISTER.md`.
3. The single checklist is `docs/MASTER_GAP_REGISTER.csv` plus vibeloop2's trace (queue #143). Do not start a second matrix.
4. Work in your own git worktree. Never use a bare `git stash`.

## Rules from the owner
- No deploys to staging or production until the owner says "deploy". Nothing goes directly to `main`.
- One working branch: `Krishna35250` (owner, 3 Dec 2026). Never create or push another branch.
- No secrets in the repository or in GitHub. Keys live only in the owner's local keys folder.
- No real money, no store publishing and no broadcast to real users without the owner.
- New modules ship behind a server switch that is off by default. Prices are admin settings, never hard-coded.
- Payments are verified on the server before anything is activated. No invented results, no fake analytics.
- Do not mark work done without tests and evidence. Do not rebuild what already works; extend it.

## Engineering conventions
- One Alembic head. Only the holder of the migration token (`vlq migration take`) adds a revision.
- New models in `models_<module>.py` or in the module's own file; new routes in `routes_<module>.py`; `main.py` gets one line.
- `backend/app/jobs.py` is the background-job runner. The hiring module is `hiring`.
- Run tests on your own throwaway Postgres (tmpfs, unique name and port, `max_connections=400`, `max_locks_per_transaction=512`).
- Visible names come from the Lexicon (`mobile/src/lib/lexicon.ts`, `docs/NAMING_LEXICON.md`).

## At the end of a session
Add an entry to `docs/SESSION_HANDOFF.md`: pull requests, migrations, switches, tests run, known issues, the exact next task.
