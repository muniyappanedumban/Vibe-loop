# HUSH & GLOW social spec — §22 notifications, §23 security, §13 location (vibeloop4, vlq #338, 28 Nov 2026)

| Requirement | Status | Where / test |
|---|---|---|
| §22 Notification types + per-type preferences | VERIFIED (this branch) | `GET/PUT /me/notification-types` — every type grouped by category; push and in-app (social) honour it; calls, payments, security/legal stay on; `test_notify_guard::test_notification_types` |
| §22 Per-category switches, quiet hours, grouping | VERIFIED (develop) | `/me/push-prefs`, `push.in_quiet_hours`, `notice_grouping.py` |
| §22 Daily cap, sandbox, money pushes without amounts | VERIFIED (this branch) | `limits.pushDailyCapSocial`, `safety.pushSandbox`, generic money push text |
| §22 Mute-until / pause | owned by vibeloop5 (curated #033/038) | — |
| §23 Signed, short-lived media URLs; editing the URL can't bypass | VERIFIED (develop) | `routes_media._media_sig` + `exp` check (`can_read_private`), 404 not 403; paid media signed links #331 |
| §23 Watermark-free / UHD download entitlement | owned with paid content (#331 / #174) | entitlement per media + quality via the same signed links |
| §23 Rate limits | VERIFIED (develop) | `ratelimit.enforce` / `write_limit` on writes, OTP, refresh (per user + IP), uploads |
| §13 Location sharing: opt-in, off by default, chosen recipients, revocable, expiring, never on public profile | VERIFIED (develop) | Orbit: `features.orbit` default **off**; `POST /orbit/shares` to chosen people with TTL presets; `DELETE /orbit/shares/{id}`; public site renders no location; Vibe Shield flags live shares |
| §13 Exact location only per share, never by default | VERIFIED by design | only inside an active Orbit share; map zones (`zone_shapes`) never store a person's position |
