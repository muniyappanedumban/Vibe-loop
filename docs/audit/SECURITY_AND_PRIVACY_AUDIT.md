# Security and privacy audit (index)

Status as of 27 Nov 2026, develop @ 4017456

## Where to look

| Question | Doc |
|---|---|
| Controls in place | [SECURITY.md](../SECURITY.md) |
| Security, privacy and DPDP compliance status | [26_SECURITY_PRIVACY_COMPLIANCE.md](../26_SECURITY_PRIVACY_COMPLIANCE.md) (26 Nov), [COMPLIANCE.md](../COMPLIANCE.md) |
| Open findings | [SECURITY_PRIVACY_FINDINGS.md](../SECURITY_PRIVACY_FINDINGS.md) (lands with PR #169) |
| Hush encryption | [19_HUSH_ENCRYPTION_THREAT_MODEL.md](../19_HUSH_ENCRYPTION_THREAT_MODEL.md) |
| Abuse, trust and safety | [22_TRUST_SAFETY_OPERATIONS.md](../22_TRUST_SAFETY_OPERATIONS.md) |
| Supply chain and dependencies | [SUPPLY_CHAIN_SECURITY_AUDIT.md](../SUPPLY_CHAIN_SECURITY_AUDIT.md) (27 Nov), [DEPENDENCY_AND_LICENSE_AUDIT.md](DEPENDENCY_AND_LICENSE_AUDIT.md), [SECURITY_SCAN.md](../SECURITY_SCAN.md) |
| System threat model | [../security/THREAT_MODEL.md](../security/THREAT_MODEL.md) |
| Incidents | [27_RUNBOOKS_INCIDENT_RESPONSE.md](../27_RUNBOOKS_INCIDENT_RESPONSE.md), [INCIDENT_RESPONSE.md](../INCIDENT_RESPONSE.md) |
| Data governance | [DATA_GOVERNANCE_REGISTER.md](../DATA_GOVERNANCE_REGISTER.md) |

## New verified items (this pass)

- Admin RBAC sweep on staging: 146 admin GET routes, 0 failures. Anonymous and non-staff callers get 401/403; 16 routes with path params were not swept ([RELEASE_ACCEPTANCE_EVIDENCE.md](../RELEASE_ACCEPTANCE_EVIDENCE.md)). PARTIALLY COMPLETE.
- The admin web bundle still ships unused Vite template files with third-party logos ([MEDIA_ASSETS_AUDIT.md](MEDIA_ASSETS_AUDIT.md)). PENDING_REVIEW. This is a hygiene item, not a security flaw.
- Landing privacy policy, terms and cookie policy need legal review (`landing/docs/CONTENT_SOURCES.md`). PENDING_REVIEW.
