import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { cut, goesBack, hidden, isNew, look, memory, notASetting, rows, saves } from '../src/formMemory.ts';

const form = (o: Record<string, string>) => new Map(Object.entries(o)); const name = (k: string) => k;

test('what a person changed: was and now, and nothing once it is put back', () => {
  const typed = { kind: 'typed' } as const;
  let m = memory(form({ fee: '5', days: '7' })); m = look(m, form({ fee: '8', days: '7' }), typed);
  assert.deepEqual(rows(m, form({ fee: '8', days: '7' }), name), [{ label: 'fee', was: '5', now: '8' }]);
  m = look(m, form({ fee: '8', days: '9' }), typed); assert.equal(rows(m, form({ fee: '8', days: '9' }), name).length, 2);
  m = look(m, form({ fee: '5', days: '9' }), typed); assert.deepEqual(rows(m, form({ fee: '5', days: '9' }), name).map(r => r.label), ['days']);
});

test('another item loaded into the form is not a change: the choice and its new values start afresh', () => {
  const start = form({ plan: 'Basic', price: '100' });
  let m = look(memory(start), form({ plan: 'Pro', price: '250' }), { kind: 'choice', by: 'plan' }); assert.deepEqual(rows(m, form({ plan: 'Pro', price: '250' }), name), [], 'the values came with the choice');
  m = look(m, form({ plan: 'Pro', price: '300' }), { kind: 'typed' }); assert.deepEqual(rows(m, form({ plan: 'Pro', price: '300' }), name), [{ label: 'price', was: '250', now: '300' }]);
  m = look(m, form({ plan: 'Pro', price: '400' }), { kind: 'none' }); assert.deepEqual(rows(m, form({ plan: 'Pro', price: '400' }), name), [], 'the answer to a save came back');
  assert.equal(rows(look(memory(start), form({ plan: 'Pro', price: '100' }), { kind: 'choice', by: 'plan' }), form({ plan: 'Pro', price: '100' }), name).length, 1, 'a choice that changes only itself is a change');
});

test('a button that turns one thing on is a change, one that puts things back or opens another item is not', () => {
  const off = form({ on: 'OFF', fee: '5' });
  assert.equal(rows(look(memory(off), form({ on: 'ON', fee: '5' }), { kind: 'press' }), form({ on: 'ON', fee: '5' }), name).length, 1);
  assert.deepEqual(rows(look(memory(off), form({ on: 'ON', fee: '9' }), { kind: 'press' }), form({ on: 'ON', fee: '9' }), name), []);
  assert.deepEqual(rows(look(memory(off), form({ on: 'ON', fee: '5' }), { kind: 'back' }), form({ on: 'ON', fee: '5' }), name), []);
  for (const w of ['Discard', 'Edit', 'Open', 'Next', 'Reset']) assert.ok(goesBack(w), w); for (const w of ['Save', 'On', 'Newsletter']) assert.ok(!goesBack(w), w);
});

test('a field that appears later keeps the value it came with, and one that is gone is no longer listed', () => {
  let m = look(memory(form({ on: 'OFF' })), form({ on: 'ON', limit: '20' }), { kind: 'press' }); assert.deepEqual(rows(m, form({ on: 'ON', limit: '20' }), name).map(r => r.label), ['on']);
  m = look(m, form({ on: 'ON', limit: '30' }), { kind: 'typed' }); assert.deepEqual(rows(m, form({ on: 'ON', limit: '30' }), name).map(r => r.was), ['OFF', '20']);
  m = look(m, form({ on: 'ON' }), { kind: 'typed' }); assert.deepEqual(rows(m, form({ on: 'ON' }), name).map(r => r.label), ['on']);
});

test('which buttons save, which fields are no setting, and what is never shown', () => {
  for (const w of ['Save', 'Save tiers as a draft', 'Update', 'Set', 'Publish', 'Confirm and save']) assert.ok(saves(w), w);
  for (const w of ['Add', 'Settings', 'Send', 'Search', 'Discard', 'Test', 'Settle']) assert.ok(!saves(w), w);
  for (const l of ['Why this change', 'Reason', 'Search people', 'Filter by state', 'Note']) assert.ok(notASetting(l), l);
  for (const l of ['Notes shown to people', 'Fee percent', 'Finder radius']) assert.ok(!notASetting(l), l);
  assert.ok(hidden('Key secret') && hidden('Webhook token') && !hidden('Keyboard')); assert.equal(cut('  '), 'Empty'); assert.equal(cut('x'.repeat(200)).length, 80);
  assert.ok(isNew(['', ' ']) && !isNew(['', 'x']) && !isNew([]));
});

test('it is mounted once, and only reads the page', () => {
  assert.equal(readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8').split('<FormChanges />').length, 2);
  const w = readFileSync(new URL('../src/formWatch.ts', import.meta.url), 'utf8'); assert.doesNotMatch(w, /preventDefault|stopPropagation|\.value\s*=[^=]|\.checked\s*=[^=]|innerHTML/);
});
