# V2 release tests (spec §21) — where each one lives

vlq #183 · dendo-01 · 28 Nov 2026. One row per test the V2 spec names. "Covered" means a test exists on develop or on the
named open branch; it becomes release evidence only once that branch merges and the suite passes in CI. Gaps are listed
honestly — the module owner adds the test with the feature.

| §21 test | Status | Test (branch) |
|---|---|---|
| Cross-tenant access | Covered | `test_v2_release_hiring.py::test_cross_tenant_hiring_isolation`, `::test_org_membership_cannot_be_forged` (task/170-hiring-dendo-01) |
| Both-platform dedupe | Covered (applications) | `test_v2_release_hiring.py::test_parallel_applications_get_one_id` (hiring); risk dedupe in `test_risk.py` (develop) |
| QR replay / expiry | Covered | scoped codes `test_stepup.py::test_scoped_codes` (develop); group admission codes in #302 |
| Kick during call | **Gap** | belongs with Calls v2 (#319, vibeloop2) |
| Nested-room leakage | **Gap** | belongs with nested rooms (#302) |
| Concurrent three-view requests | Covered | `test_peekvault.py` (develop) |
| 4 GB / 100 GB boundaries | Covered | quota race + caps in #299 (task/167-large-transfer-dendo-01) |
| Interrupted upload | Covered | resumable upload `test_v4.py` (develop) |
| Malicious ZIP | Covered | `test_archive_check.py` (develop) |
| New device rejection | Covered | `test_device_login.py`, `test_login_safety.py` (develop) |
| OTP brute force | Covered | `test_v2.py::test_otp_wrong_attempts_lock` (develop); single-use code race in #281 |
| Duplicate webhook | Covered | `test_refund_rail.py::test_razorpay_send_then_webhook_settles` (replay is a no-op, develop) |
| Credit race | **Gap until #287** | service credits (#287, vibeloop3) |
| Zone boundary / unknown location | **Gap until #309** | ZoneLock (#309, vibeloop3) |
| Campaign edit | **Gap until #313** | campaign wizard versions (#313, vibeloop3) |
| Consent withdrawal | Partial | voice consent (#401); lead consent receipt in #269; marketing consent in #306 |
| Group closure | **Gap until #302** | Wrapup / temporary groups (#302) |
| Feature-flag enforcement on API / web | Covered | `test_api.py::test_kill_switch_blocks_publish`, `test_modules_separation.py` (develop), `hiring.enabled` 503 (hiring), `features.duets` (task/duet-dendo-01) |
| Refund | Covered | `test_refund_rail.py`, `test_deferral.py` (develop) |
| SSR cache leakage | Covered | `test_v2_release_web.py` (this branch): public pages identical for every visitor, private/teen/hidden profiles 404, API never shared-cacheable |

Load test, backup restore, migration rollback, incident runbook, accessibility and store builds are tracked under EM-24/EM-25 (vibeloop1).
