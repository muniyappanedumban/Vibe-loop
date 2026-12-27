// The safe word's alarm (lib/safeAlarm.ts, features.safeWord OFF): kept without a connection, tried again for a day, never dropped for an answer nobody expected.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { AGAIN_MS, LIVE_MS, lateBy, nextTry, shown, tried, written, type Alarm } from '../src/lib/safeAlarm.ts';
const T0 = 1_800_000_000_000, wait: Alarm = { at: T0, tries: 0, state: 'wait' };
test('no connection, a busy server or an odd answer: it waits, and is tried again after 5 s, slower, never later than 5 minutes', () => {
  let a: Alarm | null = written(null, T0); assert.deepEqual(a, wait);
  const waits: (number | null)[] = []; for (const s of [0, 503, 429, 401, 403, 0, 0, 0]) { waits.push(nextTry(a)); a = tried(a!, s, T0 + 60_000); }
  assert.deepEqual(waits, [5000, 10_000, 20_000, 40_000, 80_000, 160_000, 300_000, 300_000]); assert.equal(a?.state, 'wait');
});
test('told, nobody chosen, switched off, a day over: each ends the tries', () => {
  assert.deepEqual([200, 409].map(s => tried(wait, s, T0)?.state), ['sent', 'nobody']); assert.equal(tried(wait, 404, T0), null);
  assert.equal(tried(wait, 0, T0 + LIVE_MS)?.state, 'late'); for (const state of ['sent', 'nobody', 'late'] as const) assert.equal(nextTry({ ...wait, state }), null);
});
test('the word again keeps the first time while it waits; after it went out it is a new alarm, but not from the same tap', () => {
  assert.equal(written(wait, T0 + 90_000).at, T0); const sent: Alarm = { ...wait, state: 'sent' };
  assert.equal(written(sent, T0 + 1000), sent); assert.equal(written(sent, T0 + 60_000).at, T0 + 60_000);
  assert.equal(lateBy(wait, T0 + 25 * 60_000 + 5), 25); assert.equal(lateBy(wait, T0 - 5), 0); assert.equal(shown(wait, T0 + LIVE_MS + AGAIN_MS), null);
});
test('all words the person sends are asked, in every kind of chat, and the word belongs to one account', () => {
  const chat = readFileSync('src/chat/useChat.ts', 'utf8'), lib = readFileSync('src/lib/safeWord.ts', 'utf8');
  for (const f of ['sendEncrypted', 'sendSealed']) assert.match(chat.slice(chat.indexOf(`async ${f}(convId`), chat.indexOf(`async ${f}(convId`) + 420), /if \(!sendId\) heed\(text\)/, f);
  for (const [f, call] of [['async send(convId', 'heed(body.text)'], ['async sendOrKeep(convId', 'heed(text)']]) assert.ok(chat.slice(chat.indexOf(f), chat.indexOf(f) + 900).includes(call), f);
  assert.doesNotMatch(lib, /useConfig/);      // a saved word is heeded also when the switch was turned off since
  assert.match(lib, /vl\.safeWord\.\$\{id\}/); assert.match(lib, /onForgetAccount\(id => \{ AsyncStorage\.multiRemove\(\[KEY\(id\), WAITS\(id\)\]\)/);
});
