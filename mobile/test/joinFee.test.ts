import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { placeReady, accessWorth, joinOn, joinStep, textsDone, timeLeft, type Join } from '../src/lib/joinFee.ts';
const fee = { amount: 1234, gst: null, gstPercent: null, currency: 'INR', place: null, canSayPlace: false };
const j = (x: Partial<Join>): Join => ({ state: 'wait', kind: 'join', need: null, fee, pay: null, paid: null, ...x });
const pay = (status: any) => ({ orderId: 'o1', status, payUrl: 'https://x', at: 1 });
test('the server opens the account, nothing else does', () => {
  assert.equal(joinStep(j({}), null), 'pay');
  assert.equal(joinStep(j({ pay: pay('paid') }), 'o1'), 'pay');      // a paid page alone is no open account
  assert.equal(joinStep(j({ state: 'open' }), null), 'home');
  const open = j({ state: 'open', paid: { amount: 1, orderId: 'o1', at: 1 } });
  assert.equal(joinStep(open, 'o1'), 'done'); assert.equal(joinStep(open, null), 'home'); assert.equal(joinStep(open, 'other'), 'home');
  assert.equal(joinStep(j({ state: 'stopped', pay: pay('created') }), 'o1'), 'stopped');
});
test('what is asked first, then the place, then the price', () => {
  for (const [need, step] of [['birthDate', 'birth'], ['idProof', 'id'], ['parentConsent', 'parent'], ['placeCheck', 'check'], ['place', 'place']] as const) assert.equal(joinStep(j({ need, pay: pay('failed') }), null), step);
  const p = j({ fee: { ...fee, canSayPlace: true } }); assert.equal(joinStep(p, null), 'place'); assert.equal(joinStep(p, null, false, true), 'pay');
  assert.equal(joinStep(j({ fee: { ...fee, canSayPlace: true, place: 'Kerala' } }), null), 'pay');
});
test('a running payment waits; a failed one may be tried again', () => {
  for (const s of ['created', 'unknown']) { assert.equal(joinStep(j({ pay: pay(s) }), null), 'waiting'); }
  for (const s of ['failed', 'expired']) { assert.equal(joinStep(j({ pay: pay(s) }), 'o1'), 'failed'); assert.equal(joinStep(j({ pay: pay(s) }), 'o1', true), 'pay'); }
});
test('the place step asks only for what the server needs', () => {
  const v = { state: 'TN', district: '', city: '', pin: '' }; assert.equal(placeReady(undefined, v), true); assert.equal(placeReady(undefined, { ...v, state: null }), false);
  assert.equal(placeReady(['pin'], { ...v, state: null, pin: '62352' }), false); assert.equal(placeReady(['pin'], { ...v, state: null, pin: '623526' }), true); assert.equal(placeReady(['state', 'district'], v), false);
});
test('texts, time and switches', () => {
  const t = [{ slug: 'a', title: 'A', version: 2, accepted: false }, { slug: 'b', title: 'B', version: 1, accepted: true }];
  assert.equal(textsDone(t, {}), false); assert.equal(textsDone(t, { 'a@1': true }), false); assert.equal(textsDone(t, { 'a@2': true }), true); assert.equal(textsDone(undefined, {}), true);
  assert.equal(timeLeft(null, 5), null); assert.equal(timeLeft(125_000, 0), '2:05'); assert.equal(timeLeft(1, 9_000), '0:00'); assert.equal(timeLeft(86_398_000, 0), '23 h 59 min');
  assert.equal(joinOn({}), false); assert.equal(joinOn(undefined), false); assert.equal(joinOn({ joinSecond: true }), true);
  assert.equal(accessWorth({ account: j({ state: 'open' }), verified: false, plan: null, editions: [], closed: [] }), false); assert.equal(accessWorth({ account: j({}), verified: false, plan: null, editions: [], closed: [] }), true);
});
test('a 403 join_fee opens the step, and a page opened from it stays', () => {
  const api = readFileSync('src/lib/api.ts', 'utf8'), app = readFileSync('App.tsx', 'utf8'), s = readFileSync('src/screens/JoinFee.tsx', 'utf8');
  assert.match(api, /data\?\.code === 'join_fee'\) useGate\.setState\(\{ kind: 'join_fee'/); assert.match(app, /routes\?\.some\(\(r: any\) => r\.name === 'JoinFee'\)/);
  for (const r of ['ContactSupport', 'RefundRequests', 'AddPhone', 'HelpNow', 'SafeArrival', 'MyData', 'DeleteAccount', 'MyReceipts']) assert.ok(s.includes(`navigate('${r}'`), r);
  assert.doesNotMatch(s + readFileSync('src/lib/joinFee.ts', 'utf8'), /subscription-policy|₹\d|'#[0-9A-Fa-f]{3,8}'/);      // no text names, no amounts, no own colours
});
