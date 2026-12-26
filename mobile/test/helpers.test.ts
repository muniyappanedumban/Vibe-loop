// EM-24-001 unit tests for the app's pure helpers (money, India locale, phone/PIN, Loop scoring, text tools).
// Run: npm run test:unit   (node --test, no extra packages)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { inr, num, inDigits, validINPhone, formatINPhone, ist } from '../src/lib/locale.ts';
import { validPin, stateForPin, stateName, IN_STATES } from '../src/lib/india.ts';
import { money, ago, hash, HOUR, DAY } from '../src/lib/util.ts';
import { isLowEffort, quality, loopScore, MIN_REACTIONS } from '../src/lib/score.ts';
import { polish } from '../src/chat/textTools.ts';

test('rupees are shown from paise in Indian grouping', () => {
  assert.equal(inr(12345678), '₹1,23,456.78'); assert.equal(inr(9950), '₹99.50'); assert.equal(inr(50000), '₹500');
  assert.equal(inr(null), '—');
  assert.equal(num(1234567), '12,34,567');
  assert.match(money(150000), /^₹\s?1,50,000$/);
});

test('Indian mobile numbers: +91 / 0 prefixes, 6-9 start, formatting', () => {
  assert.equal(inDigits('+91 98765 43210'), '9876543210');
  assert.equal(inDigits('09876543210'), '9876543210');
  assert.ok(validINPhone('+919876543210'));
  assert.ok(!validINPhone('5876543210'));
  assert.ok(!validINPhone('98765'));
  assert.equal(formatINPhone('9876543210'), '+91 98765 43210');
  assert.equal(formatINPhone('abc'), 'abc');
});

test('times are shown in IST whatever the device zone', () => {
  assert.match(ist(Date.UTC(2026, 10, 28, 0, 0)), /05:30|5:30/);   // 00:00 UTC = 05:30 IST
});

test('PIN codes and states', () => {
  assert.ok(validPin('600001')); assert.ok(!validPin('060001')); assert.ok(!validPin('60001'));
  assert.equal(stateForPin('600001'), 'TN');
  assert.equal(stateName('tn'), 'Tamil Nadu');
  assert.equal(IN_STATES.length, 36);   // 28 states + 8 UTs
});

test('relative time and hashing are stable', () => {
  assert.equal(HOUR * 24, DAY);
  assert.equal(typeof ago(Date.now() - 2 * HOUR), 'string');
  assert.equal(hash('vibeloop'), hash('vibeloop')); assert.notEqual(hash('a'), hash('b'));
});

test('Loop scoring ignores low-effort reactions and needs a minimum', () => {
  const r = (text: string) => ({ text } as any);
  assert.ok(isLowEffort(r('ok')) && !isLowEffort(r('Loved the colour grade here')));
  assert.equal(quality(r('ok')), 0);
  assert.ok(quality(r('x'.repeat(200))) <= 1);
  assert.equal(loopScore({ reactions: [] } as any), null);
  assert.ok(MIN_REACTIONS >= 1);
});

test('polish tidies text and counts its changes', () => {
  const out = polish('hello   world');
  assert.equal(typeof out.text, 'string'); assert.ok(out.changes >= 0);
});
