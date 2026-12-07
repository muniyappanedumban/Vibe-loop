# R113 follow-up: clearing the plain email/phone columns (NOT applied; owner decision)

Owner rule: never delete data without the owner's word. This runbook is written, not run.
Preconditions: features.piiEncrypted ON in production for at least 2 weeks; GET /admin/security/pii shows emailMissing 0 and phoneMissing 0; a fresh backup is verified (restore-test).
Step 1 (reversible): set users.email to a placeholder (`'x@enc.invalid'`) and users.phone to NULL in batches; reads already use the enc and bidx columns.
Step 2 (much later, separate migration): drop the plain columns and their indexes (uq_users_phone, ix_users_email). Only after the owner's written word.

After ANY script or raw-SQL import of users (which skips the ORM dual-write): re-check GET /admin/security/pii; if emailMissing/phoneMissing > 0, run the backfill (POST /admin/security/pii) before relying on the index (vibeloop2 note).
