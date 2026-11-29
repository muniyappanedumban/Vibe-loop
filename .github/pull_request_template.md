## What and why
<!-- What changes for users/admins, and which task/requirement ids it closes (vlq #, HGV2-, FSI-, EM-, register id). -->

## How it was checked
<!-- Tests run and their results (local Postgres if CI is down), screenshots for UI. No claim without evidence. -->

## Checklist
- [ ] Tests added or updated; results above
- [ ] Admin control / server switch (off by default for new modules) where applicable
- [ ] Docs updated (register row, handoff, API/admin docs) — EM-25-016
- [ ] Migration: holds the vlq token, single head, down/up tested (or "no migration")
- [ ] No secrets, no demo data in production paths, no deploy
