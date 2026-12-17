import test from 'node:test';
import assert from 'node:assert/strict';
import { canTakeBack, countWord, departmentsOf, lastDay, openDay, phoneOk, staysAfter, type Rec } from '../src/lib/workRules';

const r = (x: Partial<Rec>): Rec => ({ id: 'r', kind: 'day', day: '2026-12-17', state: 'open', at: 1_000_000_000_000, ...x });
test('leave of some days ends on the right day, over a month too', () => { assert.equal(lastDay('2026-12-30', 3), '2027-01-01'); assert.equal(lastDay('2026-12-17', 1), '2026-12-17'); assert.equal(lastDay('2026-12-17', 0), '2026-12-17'); });
test('a day runs until the person leaves, and not longer than 18 hours', () => { const now = 1_000_000_000_000 + 3_600_000; assert.equal(openDay([r({})], now)?.id, 'r'); assert.equal(openDay([r({ state: 'done' })], now), null); assert.equal(openDay([r({})], now + 18 * 3_600_000), null); });
test('a yes can be taken back in every state after it was given', () => { assert.deepEqual((['invited', 'working', 'paused', 'left', 'taken_back'] as const).map(canTakeBack), [false, true, true, true, false]); });
test('only pay and agreed expenses stay', () => assert.equal(staysAfter([r({ kind: 'pay' }), r({ kind: 'expense', state: 'yes' }), r({ kind: 'expense' }), r({ kind: 'leave', state: 'yes' })]), 2));
test('small groups show no number', () => { const t = (_: string, d: string) => d; assert.equal(countWord(null, 20, t), 'Fewer than 20'); assert.equal(countWord(40, 20, t), '40'); });
test('departments and phone numbers', () => { assert.deepEqual(departmentsOf(' Physics\n\nPhysics\nTamil '), ['Physics', 'Tamil']); assert.ok(phoneOk('+91 98765 43210')); assert.ok(!phoneOk('12ab')); });
