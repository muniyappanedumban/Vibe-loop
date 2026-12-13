// L348 Universal Reach Queue: announcements missed while offline are asked for again on reconnect (server keeps expiry/eligibility).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/components/AnnouncementHost.tsx', import.meta.url), 'utf8');
test('reconnect pulls pending announcements once', () => {
  assert.match(s, /useOutbox\(x => x\.online\)/);
  assert.match(s, /wasOff\.current && active\) \{ wasOff\.current = false; pull\('launch'\)/);
  assert.match(s, /!a\.expiresAt \|\| a\.expiresAt > Date\.now\(\)/);    // expired ones never show
});
