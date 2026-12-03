// An ad's button calls the business only with the admin's switch and a plain number; otherwise it opens the ad's page as before.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { adButton } from '../src/lib/adButton';
const ad = (phone?: string | null, o: object = {}) => ({ cta: 'Learn more', url: 'https://x.in', creative: { phone }, ...o });
test('Call now: the number of the ad, only while the switch is ON', () => {
  assert.deepEqual(adButton(ad('+91 98765-43210'), true), { title: 'Call now', url: 'tel:+919876543210', phone: '+919876543210' });
  assert.deepEqual(adButton(ad('+919876543210', { url: null }), true)?.url, 'tel:+919876543210');
  assert.deepEqual(adButton(ad('+919876543210'), false), { title: 'Learn more', url: 'https://x.in' });
});
test('anything that is not a plain number is never dialled, and a link is never called "Call now"', () => {
  for (const n of ['*21*9876543210#', '112', 'javascript:1', '9876543210,,1', '', null, undefined]) assert.deepEqual(adButton(ad(n, { cta: 'Call now' }), true), { title: 'Learn more', url: 'https://x.in' }, String(n));
  assert.equal(adButton(ad(null, { url: null }), true), null); assert.equal(adButton(null, true), null); assert.equal(adButton({ cta: 'Shop now', url: 'https://x.in' }, true)?.title, 'Shop now');
});
test('every ad place uses the one button', () => {
  const s = readFileSync(new URL('../src/components/Sponsored.tsx', import.meta.url), 'utf8');
  assert.equal((s.match(/useAdButton\(ad, ev\.click\)/g) ?? []).length, 3); assert.equal((s.match(/Linking\.openURL/g) ?? []).length, 1); assert.match(s, /adCallButton === true/);
});
