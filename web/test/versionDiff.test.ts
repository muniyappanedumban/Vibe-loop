// R113 batch 4: version history diff (vibeloop8 bb793dc78 shape: newest first [{action, note, by, at, snapshot}]).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { diffSnapshots, show, label, withDiffs, type Version } from '../src/versionDiff.ts';

const at = Date.parse('2026-12-02T09:00:00+05:30');
const base = { name: 'Diwali', budget: 200000, dailyCap: null, startAt: at, placements: ['feed'], targeting: { countries: ['IN'], ageMin: 18 }, status: 'draft' };
const d = (a: object, b: object) => diffSnapshots(a as Record<string, unknown>, b as Record<string, unknown>).map(c => `${c.kind} ${c.field}: ${c.before} -> ${c.after}`);

test('unchanged snapshots give no changes', () => assert.deepEqual(d(base, { ...base }), []));
test('a changed field shows before and after; money in rupees from paise', () =>
  assert.deepEqual(d(base, { ...base, budget: 250050 }), ['changed budget: ₹2,000.00 -> ₹2,500.50']));
test('added and removed fields', () => {
  assert.deepEqual(d(base, { ...base, dailyCap: 50000 }), ['added dailyCap: — -> ₹500.00']);
  const { status: _s, ...noStatus } = base;
  assert.deepEqual(d(base, noStatus), ['removed status: draft -> —']);
});
test('nested targeting is compared field by field', () =>
  assert.deepEqual(d(base, { ...base, targeting: { countries: ['IN'], ageMin: 21, interests: ['food', 'travel'] } }),
    ['changed targeting.ageMin: 18 -> 21', 'added targeting.interests: — -> food, travel']));
test('dates in IST, arrays listed', () => {
  const r = d(base, { ...base, startAt: at + 864e5, placements: ['feed', 'explore'] });   // am/AM casing depends on the ICU build
  assert.match(r[0], /^changed startAt: 2 Dec 2026, 09:00 (am|AM) IST -> 3 Dec 2026, 09:00 (am|AM) IST$/); assert.equal(r[1], 'changed placements: feed -> feed, explore');
});
test('objects and object arrays are summarised readably', () => {
  assert.equal(show('creative', { title: 'Hi', adultsOnly: true }), 'title: Hi; adults only: Yes');
  assert.equal(show('media', [{ id: 'm1' }, { id: 'm2' }]), '2 items');
  assert.equal(show('interests', []), 'none');
  assert.equal(label('targeting.ageMin'), 'Targeting · age min');
});
test('newest first: each step against the older one; the oldest has nothing to compare', () => {
  const vs: Version[] = [
    { action: 'approved', note: '', by: 'VibeLoop review', at: at + 2, snapshot: { ...base, status: 'approved' } },
    { action: 'created', note: 'first', by: '@d', at, snapshot: base },
  ];
  const w = withDiffs(vs);
  assert.deepEqual(w[0].changes?.map(c => `${c.field}:${c.before}>${c.after}`), ['status:draft>approved']);
  assert.equal(w[1].changes, null);
  assert.equal(w[0].by, 'VibeLoop review');
});
test('a missing snapshot compares as nothing', () => assert.deepEqual(diffSnapshots(null, base), []));
