import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const page = readFileSync(new URL('../src/pages/WorkPricing.tsx', import.meta.url), 'utf8'), server = readFileSync(new URL('../../backend/app/price_book.py', import.meta.url), 'utf8');
// The page is a .tsx, so the rule is taken out of it: the panel must never refuse what the server allows, or the other way round.
const fn = page.slice(page.indexOf('export function outOfRange'), page.indexOf('const rs =')).replace('export ', '').replace(/\(section: string, paise: number, code = ''\): string \| null/, "(section, paise, code = '')");
const outOfRange = new Function(`const SERVICE = new Set(['jobs', 'leads']); const REFERENCE_ONLY = new Set(['lead_packs']); ${fn}; return outOfRange;`)() as (s: string, p: number, c?: string) => string | null;
test('one check by a person may cost up to ₹49, every other service stays at ₹9', () => {
  const c = 'jobs.professional_verification_review';
  assert.equal(outOfRange('jobs', 4900, c), null); assert.ok(outOfRange('jobs', 5000, c)); assert.ok(outOfRange('jobs', 4900, 'jobs.internship_requirement_posting')); assert.ok(outOfRange('jobs', 4900));
  assert.match(server, /"jobs\.professional_verification_review": \(100, 4900\)/);
});
test('the downloads of LoopVib Sites are on the page, with the range of the server', () => {
  assert.match(page, /\['sites', /); assert.equal(outOfRange('sites', 100), null); assert.equal(outOfRange('sites', 1_000_000), null); assert.ok(outOfRange('sites', 0)); assert.ok(outOfRange('sites', 1_000_001));
  assert.match(server, /"site_download": \(100, 1_000_000\)/);
});
