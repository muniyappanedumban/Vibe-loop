# System threat model (STRIDE summary)

Status as of 27 Nov 2026, develop @ 4017456

This is the system-level view only. Details: Hush E2EE in [19_HUSH_ENCRYPTION_THREAT_MODEL.md](../19_HUSH_ENCRYPTION_THREAT_MODEL.md), abuse in [22_TRUST_SAFETY_OPERATIONS.md](../22_TRUST_SAFETY_OPERATIONS.md), controls in [SECURITY.md](../SECURITY.md), compliance in [26_SECURITY_PRIVACY_COMPLIANCE.md](../26_SECURITY_PRIVACY_COMPLIANCE.md), open findings in [SECURITY_PRIVACY_FINDINGS.md](../SECURITY_PRIVACY_FINDINGS.md) (lands with PR #169).

Components: mobile/web app → Caddy (TLS) → FastAPI backend → Postgres + media volume; admin SPA; TURN for calls; landing site. See [03_ARCHITECTURE_AS_IS.md](../03_ARCHITECTURE_AS_IS.md).

| STRIDE | Main system threat | Where it is handled | Status |
|---|---|---|---|
| Spoofing | Account takeover, forged staff sessions | SECURITY.md (auth, MFA, sessions); [IDENTITY_AND_ACCOUNT_LIFECYCLE.md](../IDENTITY_AND_ACCOUNT_LIFECYCLE.md) | See SECURITY.md |
| Tampering | Changed money or ledger records, changed messages | [16_LEDGER_SPINE_ACCOUNTING.md](../16_LEDGER_SPINE_ACCOUNTING.md), maker-checker; doc 19 for Hush | See docs |
| Repudiation | Staff denying an admin action | Admin audit log (SECURITY.md) | See SECURITY.md |
| Information disclosure | Chat content, location, EXIF, PII leaks | Doc 19 (Hush is PARTIAL: no ratchet or group E2EE), [18_MAPS_LOCATION_PRIVACY.md](../18_MAPS_LOCATION_PRIVACY.md), doc 26 | PARTIALLY COMPLETE |
| Denial of service | API floods, a single host | Rate limits (SECURITY.md); single EC2 host, no off-box backup ([RELIABILITY_AND_DISASTER_RECOVERY.md](../RELIABILITY_AND_DISASTER_RECOVERY.md)) | PARTIALLY COMPLETE |
| Elevation of privilege | Non-staff reaching /admin | RBAC; staging sweep 146 routes, 0 failures ([RELEASE_ACCEPTANCE_EVIDENCE.md](../RELEASE_ACCEPTANCE_EVIDENCE.md)) | PARTIALLY COMPLETE (path-param routes not swept) |
| Abuse (beyond STRIDE) | Spam, harassment, CSAM, scams | Doc 22 | See doc 22 |
| Supply chain | Malicious or vulnerable dependency | [SUPPLY_CHAIN_SECURITY_AUDIT.md](../SUPPLY_CHAIN_SECURITY_AUDIT.md) | See doc |
