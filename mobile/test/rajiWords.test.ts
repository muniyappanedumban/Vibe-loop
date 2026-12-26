// The words on RAJI's own pages: every switch of the person has a line (or a reason why not), a line shows "on" only when it works, and a reminder says when it rings.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { change, dueWords, ELSEWHERE, isOn, mayGroups, ruleWords, starters, times } from '../src/lib/rajiWords';
import { ruleLine } from '../src/lib/raji';

const en = (_: string, s: string) => s;
const all = mayGroups(en, () => true, { ads: true, calls: true }).flatMap(g => g.rows);

test('every switch the server keeps has a line, or a reason why it has none', () => {
  const py = readFileSync(new URL('../../backend/app/rji_ai.py', import.meta.url), 'utf8'); const a = py.indexOf('USER_SWITCHES = ('); const keys = [...py.slice(a, py.indexOf(')', a)).matchAll(/"(\w+)"/g)].map(m => m[1]);
  assert.ok(keys.length > 15); const shown = new Set(all.flatMap(m => m.keys));
  assert.deepEqual(keys.filter(k => !shown.has(k) && !ELSEWHERE[k]), []);
  assert.deepEqual([...shown].filter(k => !keys.includes(k)), [], 'no line for a switch the server does not know');
});
test('only the parts that are open for this person are listed', () => {
  assert.deepEqual(mayGroups(en, () => false, { ads: true, calls: true }), []);
  assert.deepEqual(mayGroups(en, f => f === 'rjiPhone', { ads: false, calls: false }).map(g => [g.id, g.rows.length]), [['phone', 3]]);
  assert.ok(!mayGroups(en, () => true, { ads: false, calls: false }).flatMap(g => g.rows).some(m => m.keys[0] === 'ads' || m.keys[0] === 'calls'));
});
test('a line is on only when everything behind it is on; switching it off leaves the others', () => {
  const m = all.find(x => x.keys[0] === 'autoReply')!;
  assert.equal(isOn(m, { autoReply: true, messaging: false }), false); assert.deepEqual(change(m, true), { autoReply: true, messaging: true }); assert.deepEqual(change(m, false), { autoReply: false });
});
test('a reminder says when it rings, how often, or that it does not ring', () => {
  const at = () => '27 Dec, 9:00 am';
  assert.equal(dueWords(en, { dueAt: 5, trigger: 'daily' }, at), '27 Dec, 9:00 am · every day'); assert.equal(dueWords(en, { dueAt: 5, trigger: 'weekly', held: true }, at), '27 Dec, 9:00 am · every week · Paused');
  assert.equal(dueWords(en, { dueAt: 5, trigger: 'at' }, at), '27 Dec, 9:00 am'); assert.equal(dueWords(en, { dueAt: 5, done: true }, at), 'Done');
  assert.match(dueWords(en, { when: '' }, at), /doesn’t ring/); assert.equal(dueWords(en, { when: 'some day' }, at), 'some day');
});
test('a rule in one line; times to tap that are still ahead', () => {
  assert.equal(ruleWords(en, { when: 'keywords', keywords: ['price', 'cost'], mode: 'approve' }), 'When it has: price, cost · Ask me first'); assert.equal(ruleWords(en, { when: 'always', then: 'remind', inMin: 120 }), 'Always · In 2 h');
  const night = times(en, new Date('2026-12-26T16:00:00Z')).map(t => t.say); assert.deepEqual(night, ['in 1 hour', 'tomorrow at 9 am']); assert.equal(times(en, new Date('2026-12-26T04:00:00Z')).length, 4);
  assert.equal(starters(en)[0], 'Show my reminders');
});
test('numbers to call stand first in the chat, and a filled page keeps its words', () => {
  const care = ruleLine({ kind: 'fixed', say: 'You are not alone.', numbers: [{ n: '14416', name: 'Tele-MANAS' }, { n: '112', name: 'All emergencies' }] }, 'x')!;
  assert.deepEqual(care.actions, [{ label: '14416 · Tele-MANAS', url: 'tel:14416' }, { label: '112 · All emergencies', url: 'tel:112' }]);
  const safe = ruleLine({ kind: 'fixed', say: 'This can be stopped.', numbers: [{ n: '1930', name: 'Cyber crime helpline' }], open: 'ContactSupport' }, 'x')!;
  assert.deepEqual(safe.actions.map(a => a.route ?? a.url), ['tel:1930', 'ContactSupport']); assert.equal(safe.actions[1].label, 'Get help from a person');
  assert.deepEqual(ruleLine({ kind: 'part', say: 'Filled in.', open: 'MyDayJars', params: { amount: 500 } }, 'x')!.actions[0].params, { amount: 500 });
});
test('a talk saves through one route, with how often', () => {
  const s = readFileSync(new URL('../src/screens/RajiTalk.tsx', import.meta.url), 'utf8'); assert.match(s, /'POST', '\/rji\/reminders', \{ text: k\.text, when: w \|\| null, trigger: k\.trigger/); assert.doesNotMatch(s, /'POST', '\/rji\/tasks'/);
});
