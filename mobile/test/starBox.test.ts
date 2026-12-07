// Star Box and Find Anything: nothing from a locked, hidden or unknown chat, and looking marks nothing read.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { behindLock, hopChat, starBox } from '../src/chat/starRules.ts';
const src = (p: string) => readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');
const convs = [{ id: 'a', locked: false }, { id: 'l', locked: true }, { id: 'v', locked: false }]; const m = (id: string, convId: string, o = {}) => ({ id, convId, starred: true, at: 1, ...o });
const ids = (xs: any[], lockOn = true) => starBox(xs, convs, id => id !== 'v', lockOn, 100).map(x => x.id);
test('locked, vault and unknown chats, deleted, faded and unstarred messages are left out; newest first', () => { assert.deepEqual(ids([m('1', 'a'), m('2', 'l'), m('3', 'v'), m('4', 'gone'), m('5', 'a', { deleted: true }), m('6', 'a', { expiresAt: 100 }), m('7', 'a', { starred: false }), m('8', 'a', { at: 9 })]), ['8', '1']); });
test('chat lock switched off by the admin: nothing is locked, as in the chat itself', () => { assert.deepEqual(ids([m('2', 'l')], false), ['2']); assert.equal(behindLock(convs, true, 'l'), true); });
test('wired: the screens ask the lock, and Star Box reads without marking anything read', () => {
  const c = src('chat/screens/Chats.tsx'); assert.match(c, /res\.some\(m => shown\(m\.convId\) && free\(m\.convId\)\)/); assert.match(c, /starBox\(all, st\.convs, inView, lockOn/); assert.doesNotMatch(c.slice(c.indexOf('export function Starred')), /openConv/); assert.match(src('chat/useChat.ts'), /chatMayLoad\(id\) \? await page\(id, undefined, true\)/); });
test('009: messages in Saved only while the admin has it on; OFF by default', () => { const m = src('screens/MeSections.tsx'); assert.match(m, /savedHub === true/); assert.match(m, /tab === 'messages' && hub\) return <HushLock><Starred/); assert.match(src('../../backend/app/config_resolver.py'), /\["savedHub"\] = False/); });
test('Hop Share never sends while Hush is locked, into a locked chat, or into a hidden one', () => {
  const yes = () => true; const [a, l, v] = convs; assert.equal(hopChat([a, l], yes, true, true), a); assert.equal(hopChat([a], yes, true, false), null); assert.equal(hopChat([l, a], yes, true, true), null);
  assert.equal(hopChat([l, a], yes, false, true), l); assert.equal(hopChat([v, a], id => id !== 'v', true, true), a); assert.equal(hopChat([], yes, true, true), null);
  assert.match(src('screens/Social.tsx'), /hushIsOpen\(\)\.then\(open => \{ const last = hopChat\(/); });
