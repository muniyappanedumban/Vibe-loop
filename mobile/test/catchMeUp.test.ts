import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { catchOffered, cleanCatch, NO_CATCH, shortVersion, usesLeft, type C, type M } from '../src/chat/catchUpRules';
const now = 1_000_000; let n = 0; const m = (from: string, text: string, x: Partial<M> = {}): M => ({ id: 'm' + ++n, from, kind: 'text', text, at: now - 1000 + n, ...x });
const group: C = { id: 'g', title: 'Saturday Trip', group: true, unread: 40, locked: false, request: false }; const cfg = { on: true, perDay: 2, min: 30 };
test('the short version sorts people’s own words and invents nothing', () => {
  const list = [m('a', 'Train or car?'), m('b', 'Train. 7:15 is good'), m('c', 'Confirmed, I will book the tickets'), m('k', '@riya can you bring the camera?'), m('a', 'Where do we eat lunch?'), m('x', 'where to stay?')]; list.push({ ...m('b', 'a car is fine'), replyTo: { id: list[0].id } });
  const s = shortVersion(list, 7, 'riya', ['x'], now); assert.deepEqual(s.asked.map(l => l.from), ['k']); assert.deepEqual(s.open.map(l => l.text), ['Where do we eat lunch?']); assert.deepEqual(s.decided.map(l => l.from), ['c']);
  for (const l of [...s.asked, ...s.open, ...s.decided]) assert.ok(list.some(x => x.text === l.text)); assert.equal(shortVersion(list, 50, 'riya', [], now).missing, 43);
});
test('locked, hidden, asked-for-no, small and used-up chats are never offered', () => {
  assert.equal(catchOffered(group, 40, true, NO_CATCH, cfg, 'd'), true);
  for (const [c, u, sh, mine, cf] of [[{ ...group, locked: true }, 40, true, NO_CATCH, cfg], [group, 40, false, NO_CATCH, cfg], [{ ...group, request: true }, 40, true, NO_CATCH, cfg], [{ ...group, group: false }, 40, true, NO_CATCH, cfg], [group, 29, true, NO_CATCH, cfg],
    [group, 40, true, { ...NO_CATCH, never: ['g'] }, cfg], [group, 40, true, { ...NO_CATCH, offer: false }, cfg], [group, 40, true, { ...NO_CATCH, day: 'd', n: 2 }, cfg], [group, 40, true, NO_CATCH, { ...cfg, on: false }], [group, 40, true, NO_CATCH, undefined]] as const) assert.equal(catchOffered(c as C, u, sh, mine as any, cf as any, 'd'), false);
  assert.equal(usesLeft({ ...NO_CATCH, day: 'yesterday', n: 9 }, cfg, 'd'), 2); assert.deepEqual(cleanCatch(null), NO_CATCH);
});
test('no message word leaves the phone or is kept', () => { const s = readFileSync('src/chat/screens/CatchMeUp.tsx', 'utf8'); assert.equal((s.match(/call\(/g) ?? []).length, 1); assert.match(s, /'\/rji\/tasks'/); assert.doesNotMatch(s.slice(s.indexOf("'/rji/tasks'"), s.indexOf("'/rji/tasks'") + 160), /l\.text|c\.title|sv\./); });
