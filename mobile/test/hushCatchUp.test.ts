// Curated #082 unread catch-up, #090 action inbox: on the phone only, opt-in, admin switches OFF.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { actions, actionsOffered, brief, briefOffered, cleanMine, why, words, type C, type M } from '../src/chat/catchUpRules';
const NOW = 1_800_000_000_000; const c = (o: Partial<C> = {}): C => ({ id: 'a', title: 'Asha', group: false, unread: 2, locked: false, request: false, ...o });
const m = (id: string, text: string, o: Partial<M> = {}): M => ({ id, from: 'u1', kind: 'text', text, at: NOW - 1000 + Number(id.slice(1)), ...o }); const all = () => true;
test('only readable text', () => {
  assert.equal(words(m('m1', 'hi'), NOW), 'hi'); assert.equal(words(m('m1', 'x', { enc: {}, plain: 'secret' }), NOW), 'secret'); assert.equal(words(m('m1', 'x', { enc: {} }), NOW), null);
  for (const o of [{ kind: 'viewonce' }, { kind: 'snap' }, { deleted: true }, { expiresAt: NOW - 1 }, { enc: {}, plain: '🔒 Can’t decrypt on this device' }, { enc: {}, plain: 'Can’t decrypt on this device' }]) assert.equal(words(m('m1', 'hi', o), NOW), null);
});
test('reasons', () => { assert.equal(why('hey @riya.k look', '@riya.k'), 'mention'); assert.equal(why('hey @riya.kumar', '@riya.k'), null); assert.equal(why('Can you send the file', ''), 'ask'); assert.equal(why('bhej do', ''), 'ask'); assert.equal(why('see you tomorrow', ''), 'when'); assert.equal(why('nice photo', ''), null); });
test('hidden, locked, request, archived and Glow chats are never read', () => {
  const ms = { a: [m('m1', 'please call me')] };
  for (const [o, s] of [[{}, () => false], [{ locked: true }, all], [{ request: true }, all], [{ archived: true }, all], [{ module: 'glow' }, all]] as const) { assert.deepEqual(brief([c(o)], ms, s, '', [], NOW), []); assert.deepEqual(actions([c(o)], ms, s, '', [], [], NOW), []); }
});
test('brief: unread messages only, important first, says when there is more', () => {
  const r = brief([c({ unread: 4 })], { a: [m('m1', 'old please'), m('m2', 'can you come'), m('m3', 'ok'), m('m4', 'fine'), m('m5', 'yes'), m('m6', 'mine', { from: 'me' })] }, all, '', [], NOW);
  assert.deepEqual(r[0].lines.map(x => x.id), ['m2', 'm4', 'm5']); assert.equal(r[0].more, true);
  assert.equal(brief([c()], {}, all, '', [], NOW)[0].more, true); assert.deepEqual(brief([c({ unread: 0 })], { a: [m('m1', 'hi')] }, all, '', [], NOW), []);
});
test('actions: asks from others; gone when replied to, done or old', () => {
  const ms = { a: [m('m1', 'please pay'), m('m2', 'can you call'), m('m3', 'ok', { from: 'me', replyTo: { id: 'm2' } }), m('m4', 'please', { at: NOW - 15 * 86400_000 }), m('m5', 'please', { from: 'me' }), m('m6', 'lovely')] };
  assert.deepEqual(actions([c()], ms, all, '', [], [], NOW).map(x => x.id), ['m1']); assert.deepEqual(actions([c()], ms, all, '', ['m1'], [], NOW), []);
});
test('people you blocked are never listed', () => {
  const ms = { a: [m('m1', 'please pay', { from: 'bad' }), m('m2', 'can you call')] };
  assert.deepEqual(brief([c({ group: true })], ms, all, '', ['bad'], NOW)[0].lines.map(x => x.id), ['m2']); assert.equal(brief([c({ group: true })], ms, all, '', [], NOW)[0].lines.length, 2);
  assert.deepEqual(actions([c({ group: true })], ms, all, '', [], ['bad'], NOW).map(x => x.id), ['m2']); assert.equal(actions([c({ group: true })], ms, all, '', [], [], NOW).length, 2);
});
test('off by default, strict switches, opt-in', () => {
  for (const f of [undefined, {}, { unreadBrief: 1, actionInbox: 'on' }]) assert.equal(briefOffered(f as any) || actionsOffered(f as any), false);
  assert.deepEqual(cleanMine(null), { brief: false, actions: false, done: [] }); assert.equal(cleanMine({ done: Array(900).fill('x') }).done.length, 500);
  const s = readFileSync(new URL('../../backend/app/config_resolver.py', import.meta.url), 'utf8'); for (const k of ['unreadBrief', 'actionInbox']) assert.ok(s.includes(`BASE["features"]["${k}"] = False`), k);
});
test('nothing is sent or logged', () => { for (const f of ['catchUpRules.ts', 'catchUpStore.ts', 'screens/HushCatchUp.tsx']) assert.doesNotMatch(readFileSync(new URL('../src/chat/' + f, import.meta.url), 'utf8'), /\bcall\(|fetch\(|console\.|openConv|loadAll/, f); });
