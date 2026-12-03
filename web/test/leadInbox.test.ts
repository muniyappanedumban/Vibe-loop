import { test } from 'node:test';
import assert from 'node:assert/strict';
import { beingChecked, canReport, funnelText, joinNote, noteParts, places, reasonOk, withDepartment, type Funnel } from '../src/leadInbox.ts';
const f: Funnel = { views: 1200, responses: 1, duplicates: 0, remaining: null, byPlacement: [{ id: 'a', kind: 'web', views: 900, responses: 0, duplicates: 0 }, { id: 'b', kind: 'qr', views: 300, responses: 1, duplicates: 0 }] };
test('counts in words', () => {
  assert.equal(funnelText(f), '1,200 views · 1 answer');
  assert.equal(funnelText({ ...f, duplicates: 2, remaining: 9 }), '1,200 views · 1 answer · 2 repeat answers not counted · 9 left until your limit');
  assert.match(funnelText({ ...f, remaining: 0 }), /your limit is reached/);
});
test('places are compared only with two or more, best first', () => { assert.deepEqual(places(f).map(p => p.id), ['b', 'a']); assert.deepEqual(places({ ...f, byPlacement: f.byPlacement.slice(0, 1) }), []); });
test('a check can be asked once, for an answer that was charged', () => {
  const paid = { billing: { billed: true } };
  assert.ok(canReport({ status: 'new', ...paid })); assert.ok(!canReport({ status: 'new', billing: { billed: false } })); assert.ok(!canReport({ status: 'new' }));
  for (const status of ['disputed', 'invalid']) assert.ok(!canReport({ status, ...paid }));
  assert.ok(!canReport({ status: 'new', note: 'called\n[dispute] fake\n[staff valid] real number', ...paid })); assert.ok(beingChecked('disputed') && !beingChecked('new'));
  assert.ok(!reasonOk('  no ') && reasonOk('wrong number'));
});
test('editing a note keeps the lines of a check', () => {
  const { mine, log } = noteParts('call Monday\n[dispute] fake\n[staff valid] real'); assert.equal(mine, 'call Monday'); assert.equal(joinNote('call Tuesday ', log), 'call Tuesday\n[dispute] fake\n[staff valid] real');
  assert.equal(joinNote('', log), log); assert.deepEqual(noteParts('[todo] x'), { mine: '[todo] x', log: '' }); assert.equal(noteParts().mine, '');
});
test('departments: tidy, no two the same, at most 50', () => {
  assert.deepEqual(withDepartment(['Sales'], '  Field   team '), ['Sales', 'Field team']); assert.equal(withDepartment(['Sales'], 'sales'), null); assert.equal(withDepartment([], '  '), null);
  assert.equal(withDepartment(Array.from({ length: 50 }, (_, i) => `d${i}`), 'x'), null);
});
