import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { menuParts, menuPlace, rajiMay } from '../src/lib/msgMenu.ts';

test('the list has the owner\'s order, delete by itself, and everything rarer under More', () => {
  const p = menuParts(['heart', 'reply', 'star', 'pin', 'forward', 'copy', 'report', 'info', 'edit', 'deleteAll', 'delete', 'raji', 'react', 'more', 'close']);
  assert.deepEqual(p, { main: ['info', 'reply', 'copy', 'react', 'forward', 'pin', 'raji', 'star', 'edit'], remove: ['deleteAll', 'delete'], rest: ['heart', 'report'] });
  assert.deepEqual(menuParts(['delete', 'close']), { main: [], remove: ['delete'], rest: [] });
});
test('the list never lies on its message while one side has room', () => {
  const v = { top: 50, bottom: 800 };
  assert.deepEqual(menuPlace({ top: 100, h: 60 }, v, 500), { top: 168, max: 500 });
  assert.deepEqual(menuPlace({ top: 700, h: 60 }, v, 500), { top: 192, max: 500 });
  const mid = menuPlace({ top: 400, h: 60 }, v, 500); assert.ok(mid.top >= 468 || mid.top + mid.max <= 392); assert.ok(mid.max >= 300);
  for (const at of [{ top: -400, h: 1600 }, null]) { const t = menuPlace(at, v, 500); assert.ok(t.top > v.top + 200 && t.top + t.max === 800); }
});
test('RAJI is never offered for a message that may not leave the chat, and asks first in an encrypted one', () => {
  const m = { kind: 'text', text: 'When is the train?' };
  assert.equal(rajiMay(m, {}, false), 'ok'); assert.equal(rajiMay(m, { e2ee: true }, false), 'ask'); assert.equal(rajiMay({ kind: 'text', text: '', enc: {}, plain: 'Hello there' }, {}, false), 'ask');
  assert.equal(rajiMay({ kind: 'text', text: 'cipher', enc: {} }, {}, false), null);      // not opened on this phone
  for (const x of [{ kind: 'viewonce' }, { kind: 'snap' }, { kind: 'photo' }, { noForward: true }, { deleted: true }, { expiresAt: 9 }, { onPhone: true }]) assert.equal(rajiMay({ ...m, ...x }, {}, false), null, JSON.stringify(x));
  for (const c of [{ locked: true }, { fadeSec: 60 }, { privateMode: true }, { privacy: { inForce: true } }]) assert.equal(rajiMay(m, c, false), null, JSON.stringify(c));
  assert.equal(rajiMay(m, {}, true), null);
});
test('the list and the old sheet draw the same chips, and an encrypted text needs a yes before RAJI opens', () => {
  const s = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');
  assert.equal(s.split('{chips}</').length, 3); for (const k of ['info', 'reply', 'copy', 'forward', 'pin', 'raji', 'star', 'edit', 'deleteAll', 'delete', 'more', 'close']) assert.equal(s.split(`<CChip key="${k}" `).length, 2, k);
  assert.match(s, /may === 'ask' && !\(await confirm\(/);
});
test('a text that is being sent has every field a message row reads (the room fell over at each sent text)', () => {
  const s = readFileSync(new URL('../src/chat/useChat.ts', import.meta.url), 'utf8'), l = s.split('\n').find(x => x.includes('pending: true, replyTo: b.replyTo'))!;
  for (const f of ['reactions: []', 'starred', 'pinned', 'edited', 'deleted', 'poll', 'ref']) assert.ok(l.includes(f), f);
});
