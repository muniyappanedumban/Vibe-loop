# Identity and Account Lifecycle

Status as of 27 Nov 2026, develop @ 9b249c4

Read-only audit of how a VibeLoop account is created, signed in, secured, recovered, suspended and erased. Related docs (linked, not repeated here): [SECURITY.md](SECURITY.md), [26_SECURITY_PRIVACY_COMPLIANCE.md](26_SECURITY_PRIVACY_COMPLIANCE.md), [COMPLIANCE.md](COMPLIANCE.md), [INCIDENT_RESPONSE.md](INCIDENT_RESPONSE.md), [DATA_GOVERNANCE_REGISTER.md](DATA_GOVERNANCE_REGISTER.md).

Status values: **VERIFIED COMPLETE** (a test in `backend/tests` proves it, named) / **PARTIAL** / **MISSING** / **BROKEN** / **BLOCKED** (external dependency named). Paths are relative to `backend/` unless stated otherwise.

## 1. Lifecycle state diagram

```
            POST /auth/register (age gate, max accounts, kill switch)
                         |
                         v
   [UNVERIFIED]  users.verified=false, password_hash="!otp-only"
                         |  POST /auth/otp/verify (email code)
                         v
   [ACTIVE] <---------------------------------------------+
     |   |   \                                            |
     |   |    \-- teen (<18): writes blocked until        |
     |   |        guardian consent ------> [ACTIVE-TEEN-CONSENTED]
     |   |                                                |
     |   +-- staff/risk/speakup/spam action --> [SUSPENDED] (token_version++)
     |                                            | POST /appeals -> admin decide
     |                                            +-- reversed --------------->+
     |
     +-- POST /me/delete --> [DELETION SCHEDULED] (all sessions revoked,
     |        grace = privacy.deletionGraceDays)   token_version++)
     |               | sign in + POST /me/deletion/cancel --> [ACTIVE]
     |               | grace elapsed: purge_loop (hourly) -> purge_due
     |               v
     +-- grace=0 --> [PURGED / ANONYMISED]  users row kept: handle @deleted_xxxx,
                     email deleted+xxxx@invalid, suspended=true, settings={deletedAt}
```

Notes: there is no separate "deactivated" state; suspension and deletion both reuse `users.suspended`/`settings`. Staff accounts cannot self-delete (`routes_trust.py:request_delete`, 409).

## 2. Capability table

| Area | Capability | Status | Evidence |
|---|---|---|---|
| Sign-up | Email + handle + name registration, OTP-only (no password) | VERIFIED COMPLETE | `app/routes_identity.py:register`; `tests/test_v2.py::test_register_and_otp_happy_path` |
| Sign-up | Sign-ups kill switch / `access.signupOpen`, max accounts per email | VERIFIED COMPLETE | `register`; `tests/test_user_app.py::test_signup_closed_and_max_accounts` |
| Sign-up | Age gate (`safety.ageGate`, `safety.minAge`) and teen defaults (private, friends-only DMs, hidden) | VERIFIED COMPLETE | `app/routes_trust.py:check_age`, `apply_age`; `tests/test_trust_safety.py::test_age_gate_and_teen_defaults` |
| Sign-up | Age is self-declared birth date only; no age assurance | PARTIAL | `check_age` trusts `birthDate`; gate is off unless `safety.ageGate` set |
| Sign-up | Legacy password sign-up in `main.py` (separate from `/auth/register`) | PARTIAL | `app/main.py` (handler before `login`, uses `hash_password`, `start_session`); no dedicated test found |
| Sign-in | Password `/auth/login` (email or @handle; multi-account email picks matching password) | PARTIAL | `app/main.py:login`; only the 401 path is tested in `tests/test_api.py::test_auth_rules` |
| Sign-in | Email OTP request/verify, HMAC-hashed codes, superseding, attempt lock, expiry, no-account enumeration-safe response | VERIFIED COMPLETE | `routes_identity.py:issue_otp`, `otp_verify`; `tests/test_v2.py::test_otp_request_existing_by_email_and_handle`, `test_otp_wrong_attempts_lock`, `test_otp_expiry` |
| Sign-in | OTP resend cooldown `limits.otpResendSec` | VERIFIED COMPLETE | `otp_request`; `tests/test_user_app.py::test_upload_cap_and_otp_cooldown` |
| Sign-in | OTP delivery via MSG91 (email only) | BLOCKED (MSG91 account + admin config `msg91` enabled; otherwise only `DEMO_OTP` path) | `routes_identity.py:deliver`, `app/providers/msg91.py`; no test found exercising MSG91 |
| Sign-in | Phone / SMS OTP | MISSING | `users` has no phone column (`app/models.py` User); `deliver` emails only |
| Sessions | Per-device `auth_sessions`, list, revoke one, revoke others, logout | VERIFIED COMPLETE | `app/routes_security.py:start_session`, `my_sessions`, `revoke_session`, `revoke_others`, `logout`; `tests/test_login_safety.py::test_session_list_and_revoke`, `test_revoke_others_and_logout` |
| Sessions | Logout everywhere via `token_version` bump | VERIFIED COMPLETE | `routes_identity.py:logout_all`; `tests/test_v2.py::test_logout_all` |
| Sessions | Staff revoke all sessions for a user | VERIFIED COMPLETE | `routes_security.py:admin_revoke_all`; `tests/test_login_safety.py::test_admin_switch_and_reset` |
| MFA | TOTP setup/enable/disable, secret Fernet-encrypted, sign-in challenge ticket | VERIFIED COMPLETE | `routes_security.py:mfa_setup`, `mfa_enable`, `mfa_verify`, `sign_in_or_challenge`; `tests/test_login_safety.py::test_2fa_full_flow`, `test_2fa_bad_ticket` |
| MFA | 10 single-use recovery codes (hashed), regenerate | VERIFIED COMPLETE | `routes_security.py:new_recovery_codes`, `mfa_new_codes`; `test_2fa_full_flow` (asserts 10 codes, single use) |
| MFA | Global switch `security.twoFactor` | VERIFIED COMPLETE | `routes_security.py:mfa_on`; `tests/test_login_safety.py::test_admin_switches_off` |
| MFA | Staff MFA enforcement `security.staffMfaRequired` (off by default) | VERIFIED COMPLETE (but default OFF) | `app/perms.py:perm`; `tests/test_hardening2.py::test_staff_mfa_off_by_default`, `test_staff_mfa_required_switch` |
| MFA | Staff 2FA reset for a user | VERIFIED COMPLETE | `routes_security.py:admin_reset_2fa`; `test_admin_switch_and_reset` |
| Passkeys | WebAuthn / passkeys | MISSING | No backend code (grep "webauthn\|passkey" in `app/` empty); `mobile/src/chat/screens/Me.tsx` row "Passkeys — Not ready yet" |
| Recovery | Lost 2FA device: recovery code, or staff `2fa-reset` | VERIFIED COMPLETE | see MFA rows |
| Recovery | Lost access to email (the only identifier channel) | MISSING | No email-change or identity-reverification endpoint found; only path is support (`speakup`) + manual staff action, no documented procedure |
| Recovery | Change email on account | MISSING | `routes_identity.py:patch_profile`/`ProfilePatch` has no email field (UNKNOWN whether other routes allow it; none found) |
| Recovery | Password reset for password accounts | UNKNOWN / likely MISSING | No reset route found; OTP sign-in works for the same email and acts as de-facto reset |
| ATO defense | Rate limits (15-min window): otp_request 5, otp_verify 10, login 10, register 5, mfa_verify 8, export 3, appeal 5 | VERIFIED COMPLETE | `app/ratelimit.py:LIMITS`; `tests/test_v2.py::test_rate_limit_429`, `tests/test_hardening.py::test_write_rate_limits_per_user_and_ip` |
| ATO defense | New-device security event | VERIFIED COMPLETE | `routes_security.py:start_session` (`new_device`); `tests/test_login_safety.py::test_new_device_event` |
| ATO defense | New-device push/email alert to the user | PARTIAL | Event is recorded; no push/email sent from `start_session` found (`routes_trust.py:notify` exists but is not called there) |
| ATO defense | `mfa_failed` events | PARTIAL | `routes_security.py:mfa_verify` writes event; no test asserts it, no lockout/alerting beyond rate limit |
| ATO defense | Account activity feed for user (`/me/security-events`) and staff (`/admin/users/{uid}/security`) | PARTIAL | `routes_security.py:my_events`, `admin_user_security`; `test_non_staff_cannot_use_admin_tools` covers access control only |
| ATO defense | Password login without MFA when `security.twoFactor` off or user has no TOTP | PARTIAL | `sign_in_or_challenge` skips MFA; risk accepted by design |
| Multi-account | Up to `limits.maxAccounts` (default 5, `MAX_ACCOUNTS_PER_EMAIL`) per email; OTP verify returns sibling accounts | VERIFIED COMPLETE | `register`, `otp_verify`, `accounts_for_email`; `tests/test_user_app.py::test_signup_closed_and_max_accounts` |
| Handle | Change @ID once per 30 days, history in `handle_changes` | VERIFIED COMPLETE | `routes_identity.py:change_handle`; `tests/test_v2.py::test_handle_rules` |
| Handle | Old handle reservation / impersonation hold | UNKNOWN | `handle_problem` not inspected for reuse of released handles |
| Suspension | Suspended users rejected on every route and WS | VERIFIED COMPLETE | `tests/test_hardening.py::test_suspended_user_rejected_everywhere`, `tests/test_v6.py::test_ws_suspended` |
| Suspension | Suspend from spam, risk, speakup | VERIFIED COMPLETE | `routes_trust.py` admin spam (`u.suspended = True`), `routes_risk.py`, `routes_speakup.py`; `tests/test_risk.py::test_fake_engagement_and_suspend` |
| Appeals | Standing page, appeal ban/post, staff decide, switch | VERIFIED COMPLETE | `routes_trust.py:my_standing`, `/appeals`, `/admin/appeals/{aid}/decide`; `tests/test_trust_safety.py::test_ban_appeal_reversed`, `test_post_appeal_upheld`, `test_appeals_switch` |
| Deletion | Self-delete with typed-@ID confirm, grace period, revokes sessions, cancel by signing back in | VERIFIED COMPLETE | `routes_trust.py:request_delete`, `cancel_delete`; `tests/test_trust_safety.py::test_delete_schedule_cancel_and_purge`, `test_delete_and_export_switches` |
| Deletion | Hourly purge job (`purge_loop` -> `purge_due`) | VERIFIED COMPLETE | `routes_trust.py:purge_due`; `tests/test_trust_safety.py::test_purge_due_job` |
| Deletion | Erasure coverage of analytics tables | VERIFIED COMPLETE | `PURGE_DELETE`; `tests/test_dpdp.py::test_erasure_and_export_cover_analytics` |
| Deletion | Erasure of add-on (b2-b17) tables, `otp_requests`, `orbit_*`, `ad_events`, `speakup_tickets`, User `city/cover/pronouns/links/state` | BROKEN (gap) | Not in `PURGE_DELETE`; add-on FKs are `ON DELETE CASCADE` (`addons/routes_addons_b10.py:_fk`) but purge keeps the `users` row so cascade never fires; `purge_user` clears only bio/avatars/profile/social. See [DATA_GOVERNANCE_REGISTER.md](DATA_GOVERNANCE_REGISTER.md) |
| Export | `/me/export` (account, profile, posts, comments, media meta, chats, devices, security events, appeals, activity, guardian consent) | VERIFIED COMPLETE | `routes_trust.py:export_me`; `tests/test_trust_safety.py::test_export_has_my_data`, `tests/test_dpdp.py::test_erasure_and_export_cover_analytics`, `tests/test_hush_settings.py::test_archive_and_export` |
| Export | Money/KYC/orders, add-on data, orbit, ads in export | MISSING | Not queried in `export_me` |
| Guardian | Teen write-block until guardian confirms emailed code, or staff offline verification; KV ns `guardian` | VERIFIED COMPLETE | `routes_trust.py` §DPDP (`consent_block`, `/me/guardian-consent`, `/admin/users/{uid}/guardian-consent`); `tests/test_dpdp.py::test_guardian_consent_gate_and_email_code`, `test_guardian_code_tries_and_daily_cap` |
| Guardian | Code delivery to guardian email | BLOCKED (MSG91, same as OTP) | `request_guardian_consent` logs "guardian code delivery failed" |
| Guardian | Verifiability: anyone the teen names can approve (email possession only) | PARTIAL | `request_guardian_consent` only rejects the teen's own email |
| Nominee | DPDP s14 nominee set/clear/staff view (audited), behind `privacy.nominee` | VERIFIED COMPLETE | `routes_trust.py:get_nominee`, `set_nominee`, `clear_nominee`, `admin_nominee`; `tests/test_dpdp.py::test_nominee` |
| Nominee | Process for a nominee to act on death/incapacity | MISSING | No nominee-facing route |

## 3. Gap list (priority order)

1. **Erasure leaks (BROKEN):** ~133 add-on tables (incl. `b8_emergency_cards`, `b17_help_contacts`, `b9_confessions`, `b9_budgets`), `otp_requests` (stores email identifier + IP), `orbit_positions/orbit_shares`, `ad_events`, `safe_arrivals`, `speakup_tickets`, and User columns `city`, `cover`, `pronouns`, `links`, `state` survive `purge_user`. Cascades never fire because the `users` row is kept.
2. **No account recovery when email is lost** and no email-change flow; email is the sole identifier and OTP channel.
3. **OTP and guardian codes depend on MSG91 (BLOCKED)**; without it production cannot sign anyone in except password accounts.
4. **Staff MFA off by default** (`security.staffMfaRequired`); should be forced on in production.
5. **Passkeys/WebAuthn MISSING** (UI placeholder only).
6. **New-device alerts only logged**, not pushed/emailed; `mfa_failed` has no alerting.
7. **Password `/auth/login` happy path, MFA challenge from password login, and legacy password sign-up lack tests.**
8. **Export incomplete** for money/KYC, add-ons, orbit, ads.
9. Age assurance is self-declared; guardian verification is email possession only.
10. No nominee action process; no handle-squatting policy verified (UNKNOWN).
