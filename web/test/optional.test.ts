import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { defaultName, formName } from '../src/optional.ts';

test('an empty campaign name gets the objective and start day (IST)', () => {
  assert.equal(defaultName('reach', '2026-12-06T09:00'), 'Reach · 6 Dec');
  assert.equal(defaultName('leads', '2026-12-31T23:30'), 'Leads · 31 Dec');
  assert.match(defaultName('nope', ''), /^Campaign · \d{1,2} [A-Z][a-z]{2}$/);
});
test('an empty lead form is named after its purpose', () => {
  assert.equal(formName('  Home visits for AC service '), 'Home visits for AC service');
  assert.equal(formName(''), 'Lead form'); assert.equal(formName('x'.repeat(200)).length, 80); assert.ok(formName('a').length >= 2);
});
test('R61: only legally needed Ads Manager fields stay required', () => {
  const pages = readFileSync(new URL('../src/pages.tsx', import.meta.url), 'utf8'), reach = readFileSync(new URL('../src/reach.tsx', import.meta.url), 'utf8');
  const starred = [...new Set([...(pages + reach).matchAll(/label="([^"]+) \*"/g)].map(m => m[1]))].sort();   // the same field on two forms (Post ID: wizard + package) counts once
  assert.deepEqual(starred, ['Business email', 'Business name', 'Consent text', 'Event name', 'Event starts (IST)', 'Group ID', 'Job ID', 'Post ID', 'Service ID', 'Store item IDs', 'Total budget (₹)', 'Where', 'Which post?', "Why you're asking (shown to people)", 'Your date of birth', 'Your privacy policy URL']);   // a lead form's privacy link is a legal notice (DPDP)
  // Your date of birth (vibeloop3): business accounts are for adults and the server refuses one without the date (adult.py). Asked only while it is missing, and once.
  // gap L331 (vibeloop3): Job ID is the job ad itself; the server refuses a job ad without it (routes_ad_creatives ad_job).
  // R90 (vibeloop3): Event name / Event starts / Where (event ads) and Group ID (group-invite ads) are the creative itself, which R61 keeps required; the server refuses those ads without them (routes_ad_creatives event_of, invite_group).
});
