# Deployment and rollback

Status as of 27 Nov 2026, develop @ 4017456

Plan and steps: [30_DEPLOYMENT_ROLLBACK_PLAN.md](../30_DEPLOYMENT_ROLLBACK_PLAN.md). Commands and host layout: [deploy/staging/README.md](../../deploy/staging/README.md). Checklist: [29_RELEASE_ACCEPTANCE_CHECKLIST.md](../29_RELEASE_ACCEPTANCE_CHECKLIST.md).

| Item | Fact | Status |
|---|---|---|
| GitHub Actions CI and deploy | Runs fail before starting because of an account billing block | BLOCKED |
| CI substitute | Local CI runs the same commands as `ci.yml` on each merge train (e.g. #163: backend 603 passed, 2 skipped; admin ok; mobile tsc ok) | VERIFIED COMPLETE |
| Staging deploy | `develop` deployed over SSH using the same steps as `.github/workflows/deploy-staging.yml` (deploy/staging/README.md) | VERIFIED COMPLETE |
| Rollback | As in doc 30 | See doc 30 |
| Production | No production environment yet | NOT APPLICABLE |
