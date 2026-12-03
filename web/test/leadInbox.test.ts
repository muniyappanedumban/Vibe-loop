import { test } from 'node:test';
import assert from 'node:assert/strict';
import { beingChecked, canReport, deleteAsk, funnelText, ownNote, places, reasonOk, withDepartment, type Funnel } from '../src/leadInbox.ts';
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
  assert.ok(!canReport({ status: 'disputed', ...paid })); assert.ok(canReport({ status: 'invalid', ...paid }));      // "Not valid" first, then the check
  assert.ok(!canReport({ status: 'new', note: 'called\n[dispute] fake\n[staff valid] real number', ...paid })); assert.ok(beingChecked('disputed') && !beingChecked('new'));
  assert.ok(!reasonOk('  no ') && reasonOk('wrong number'));
});
test('the owner edits only their own words', () => {
  assert.equal(ownNote('call Monday\n[dispute] fake\n[staff valid] real'), 'call Monday'); assert.equal(ownNote('[todo] x'), '[todo] x'); assert.equal(ownNote(), ''); assert.equal(ownNote('[dispute] x'), '');
});
test('deleting a paid answer says what happens to the charge', () => {
  assert.ok(!/charge/.test(deleteAsk({ status: 'new' }))); assert.match(deleteAsk({ status: 'new', billing: { billed: true } }), /can’t be returned/); assert.match(deleteAsk({ status: 'disputed', billing: { billed: true } }), /still checking/);
});
test('departments: tidy, no two the same, at most 50', () => {
  assert.deepEqual(withDepartment(['Sales'], '  Field   team '), ['Sales', 'Field team']); assert.equal(withDepartment(['Sales'], 'sales'), null); assert.equal(withDepartment([], '  '), null);
  assert.equal(withDepartment(Array.from({ length: 50 }, (_, i) => `d${i}`), 'x'), null);
});
