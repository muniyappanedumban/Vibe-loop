# 22 · Trust & safety operations

Status as of 26 Nov 2026, develop @ cd99712. This covers how harmful content and behaviour reach staff, what staff can do about it, and which switches control it. Everything here is written from the code: `routes_trust.py`, `routes_speakup.py`, `routes_copyright.py`, `routes_blink_stickers.py`, `routes_risk.py`, `routes_reviews.py`, `routes_social2.py` (Hoods), `main.py` (`/reports`), `perms.py`, `user_app.py`.
Status words: IMPLEMENTED_NOT_VERIFIED (built and tested in CI, not yet checked on a device or staging) / PARTIAL / MISSING / UNKNOWN.
Related: [RUNBOOK.md](RUNBOOK.md) (playbooks), [27_RUNBOOKS_INCIDENT_RESPONSE.md](27_RUNBOOKS_INCIDENT_RESPONSE.md),
[26_SECURITY_PRIVACY_COMPLIANCE.md](26_SECURITY_PRIVACY_COMPLIANCE.md), [19_HUSH_ENCRYPTION_THREAT_MODEL.md](19_HUSH_ENCRYPTION_THREAT_MODEL.md).

## 1. Intake: how problems reach staff

| Channel | Who files | Where it lands (admin) | API | Notes |
|---|---|---|---|---|
| Quick report on a post | Any user | Mod Queue | `POST /reports` → `GET/PATCH /admin/reports` | `limits.autoHideReports` (default 5): a post is hidden automatically once that many *distinct* users report it |
| Speak Up ticket | Any user | Speak Up desk | `POST /speakup`, `/admin/speakup*` | Categories: harassment, violation, complaint, collab_dispute, scam, impersonation, self_harm, other. With PR #70 (vlq #92) also grievance and intimate_imagery, plus SLA timers. self_harm or urgent → shows SOS Lane (112 · 1930 · 181). Max 20 tickets per user per day unless urgent |
| Legal / government order | Staff | Speak Up (`legal_order`, 36 h clock) | `POST /admin/speakup/legal-order` | Arrives with PR #80 (vlq #105) |
| Copyright notice | Any signed-in user | Copyright Desk | `/copyright/*`, `/admin/copyright*` | Notice, then takedown or reject; one counter-notice per post, then restore. Strikes counted per author |
| Upload scanning | Automatic | Scan Queue | `scan_media` → Scanner plug; `/admin/scan-queue`, `/admin/media/{id}/scan|rescan` | `safety.scanUploads` (default **off**) holds uploads until the Scanner plug says clean, or a moderator clears them. `safety.hashBlocklist` (on) refuses known-bad SHA-256s |
| Spam detection | Automatic | Spam Shield | `/admin/spam`, `/admin/spam/{id}` | New-account limits (`spam.newAccountHours` 24, `spam.newAccountDmPerHour` 10), same text sent to many chats (`spam.bulkSameText` 8 in 10 min), auto-restrict for 24 h (`spam.autoRestrict` on) |
| Fraud & money risk | Automatic + manual scan | Risk flags | `/admin/risk/*` | Detectors: payment_velocity, repeat_refunds, creator_refunds, circular_money, shared_device, earnings_spike, fake_engagement. High-severity creator flags can hold payouts |
| Blink interactive stickers | Automatic listing | Sticker Watch | `/admin/stickers*` | hide / remove / restore; staff can read responses |
| Reviews / Vouches | Any user | Reviews | `/admin/reviews*` | hide / delete |
| Hood (community) moderation | Hood owner / mods | inside the app | `/towns/{id}/members/{uid}/kick|ban`, `/bans`, `/requests/{uid}/{decision}`, `/messages/{mid}`, `/board/{bid}` | Join approvals and mod deletes come from Hood Watch (#47). Platform staff use Admin → Hush & Hoods (`/admin/towns`) |
| Comment Guard | Each user, for their own posts | — | social prefs `commentGuard`, `guardWords` | Matching comments are held, not posted |
| Encrypted 1:1 chats | — | — | — | Staff can't read content. Moderation depends on user reports with evidence (see doc 19, T7) |

## 2. Actions staff can take

| Action | Where | Effect | Reversible |
|---|---|---|---|
| Approve / remove / escalate a report (reason code required) | Mod Queue | `removed` hides the post | Yes (unhide) |
| Warn / remove content / suspend user | Speak Up ticket | Notice to the user / hides the post or message, deactivates the product, suspends the Hood / suspends the account and signs it out everywhere | Suspension: appeal or admin |
| Takedown / reject / restore | Copyright Desk | Hides or restores the post, notifies the author | Yes |
| Clear / block media | Scan Queue | Media served or refused | Rescan |
| Add or remove a hash | Hash blocklist | Future uploads with that SHA-256 are refused | Yes |
| Restrict / clear spam flag | Spam Shield | `restrictedUntil` on the account (writes blocked) | Yes |
| Dismiss / confirm / hold / release / suspend | Risk flags | Payout hold via the ledger; suspension | Yes |
| Suspend / unsuspend, revoke sessions, reset 2FA | Members, user security | Account access | Yes |
| Decide an appeal: uphold or reverse | Appeals | Restores ban, post, media or restriction on reverse | — |
| Open / update an incident | Incidents | Timeline record | — |

Every action writes to the Paper Trail (`audit_log`) and, where a user is affected, sends them a notice.

## 3. Appeals

Users can appeal `ban`, `post`, `media` and `restrict` actions (`POST /appeals`, a reason of at least 10 characters, one open appeal per action).
The window is `safety.appealWindowDays` (default 30) and the whole feature is behind `safety.appeals` (on). Staff decide in Appeals (`/admin/appeals/{id}/decide`). Suspended users can still sign in to see Account standing and appeal; every other route returns 403.

## 4. Who can do what (staff roles, `perms.py`)

| Role | Trust & safety reach |
|---|---|
| owner, super_admin | Everything |
| moderator | moderation read/write (reports, appeals, scan queue, add-on moderation); users/content/support read |
| support | support read/write (reviews, Speak Up); users, moderation, privacy, content read |
| security_admin | security, privacy, users read/write (sessions, 2FA, E2EE stats, privacy requests); moderation, ops, audit read |
| ops_admin, finance_admin, marketing_admin, analyst | Read-only views where listed in the Role Matrix |

`security.granularRoles` off → every admin page is owner-only again.

## 5. Child safety

- Age gate on sign-up (`safety.ageGate`, `safety.minAge` 13). Under-18s are flagged `teen` and start private (`safety.teenDefaults`): private profile, only friends can message, hidden from search except exact @ID by friends.
- Ads: teens and opted-out users get contextual ranking only (ADS-1b, PR #64).
- Guardian consent for under-18s (DPDP s9) and its admin switch arrive with PR #80 (vlq #105).
- CSAM: the hash blocklist and the Scanner plug are the hooks. **No CSAM hash-matching provider (e.g. PhotoDNA-class) is connected: MISSING.** A blocklisted-file upload or a scanner child-safety verdict auto-opens a **critical** incident. RUNBOOK §3 "Child-safety content" is the playbook, and reporting to authorities is a manual step there. There is no automated reporting integration: MISSING, needs counsel.

## 6. Service levels

| Queue | Target | Enforced by code? |
|---|---|---|
| Speak Up urgent (self_harm) | Reply within the hour (admin banner) | Shown only; not timed |
| Grievances (IT Rules) | Ack 24 h, resolve 15 days; removal 72 h; intimate imagery 24 h | Yes: SLA timers and overdue filter (PR #70) |
| Legal orders | 36 h | Yes: legal_order clock (PR #80) |
| Mod Queue, Copyright, Appeals, Scan Queue | — | **No SLA timers: MISSING** |

## 7. Gaps (MISSING / UNKNOWN)

- No automated text or image classifiers. Only hashes, a configurable external scanner and keyword Comment Guard.
- No EXIF/location stripping or re-encoding of uploaded images (no image-processing code found).
- No CAPTCHA or bot detection on sign-up. Abuse defence is OTP, rate limits and new-account limits.
- No moderator wellbeing tooling (blur by default, exposure limits).
- No transparency report generation. The monthly SSMI report under the IT Rules can be built from Speak Up, Mod Queue and Copyright data when needed.
- Staffing, on-call rota and escalation contacts: UNKNOWN (an owner decision).
