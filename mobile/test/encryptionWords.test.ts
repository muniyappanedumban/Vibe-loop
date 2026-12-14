import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { CANT_OPEN, chatWords, deviceWords, hasLock, reallySealed } from '../src/lib/encryptionWords.ts';
import { again, keyPlace, ownKey } from '../src/lib/ownKey.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

for (const on of [true, false]) for (const group of [true, false]) for (const server of [true, false]) for (const key of ['k', null, '']) {
  const s = { on, group, server, key }; const want = on && !group && server && key === 'k';
  test(`chat words ${JSON.stringify(s)}`, () => {
    assert.equal(reallySealed(s), want);
    if (want) assert.equal(chatWords(s), 'Messages here are end-to-end encrypted when both phones can do it. Those ones say END-TO-END above them.'); else assert.match(chatWords(s), /isn’t end-to-end encrypted/);
  });
}
test('a missing server answer is not yes', () => assert.equal(reallySealed({ on: true, group: false, server: undefined as any, key: 'k' }), false));
test('a device without a key says so', () => assert.match(deviceWords(true, null).body, /aren’t end-to-end encrypted/));
test('off says so even with a key', () => assert.match(deviceWords(false, 'k').body, /aren’t end-to-end encrypted/));
test('with a key it still promises only some text', () => { assert.match(deviceWords(true, 'k').title, /some 1:1 text only/); assert.match(deviceWords(true, 'k').body, /can be.*END-TO-END above a message/); });
const src = (f: string) => __RFS(new URL(`../${f}`, import.meta.url), 'utf8');
test('screens no longer carry their own claims', () => {
  const all = ['Me', 'Chats', 'HushSettings'].map(f => src(`src/chat/screens/${f}.tsx`)).join('\n') + src('src/screens/Onboarding.tsx');
  for (const old of ["'Encrypted message'", '1:1 messages are end-to-end encrypted when', '1:1 text is sealed on your device', '1:1 text is encrypted on your device', '1:1 end-to-end encryption', 'on for 1:1 text']) assert.ok(!all.includes(old), old);
});
test('the public FAQ makes no flat claim', () => { const s = src('../backend/app/public_site.py'); assert.ok(!s.includes('1:1 text messages are end-to-end encrypted when both')); assert.ok(s.includes('unless the message itself shows a lock')); });
const kept = JSON.stringify({ pk: 'A', sk: 's' });
test('own key: in use and kept for this account', () => assert.equal(ownKey('A', kept), 'A'));
for (const [n, u, k] of [['none in use', null, kept], ['none kept', 'A', null], ['another account’s key in use', 'B', kept], ['unreadable', 'A', '{'], ['null kept', 'A', 'null'], ['no secret half', 'A', '{"pk":"A"}']] as const)
  test(`own key: ${n} is no key`, () => assert.equal(ownKey(u, k), null));
test('looks where e2ee.ts keeps it', () => { assert.equal(keyPlace('u/1'), 'vibeloop.e2ee.u_1'); assert.ok(src('src/chat/e2ee.ts').includes("`vibeloop.e2ee.${id.replace(/[^\\w.-]/g, '_')}`")); });
test('asking about the key never makes one', () => assert.ok(!/ensureKeys\(/.test(src('src/chat/useMyKey.ts'))));
test('no key here: the whole sentence', () => assert.equal(chatWords({ on: true, group: false, server: true, key: null }), 'This device has no encryption key, so this chat isn’t end-to-end encrypted here.'));
for (const sk of ['', 5, null]) test(`own key: secret half ${JSON.stringify(sk)} is no key`, () => assert.equal(ownKey('A', JSON.stringify({ pk: 'A', sk })), null));
test('lock: only a sealed message that was opened here', () => {
  assert.equal(hasLock({}, 'hi'), true); assert.equal(hasLock({}, ''), true);
  for (const [e, p] of [[null, 'hi'], [undefined, 'hi'], [{}, undefined], [{}, null], [{}, CANT_OPEN]] as const) assert.equal(hasLock(e, p), false);
});
test('the words for "can’t open" have one place', () => assert.ok(src('src/chat/useChat.ts').includes('?? CANT_OPEN')));
test('the message shows the lock through the rule', () => assert.equal(src('src/chat/screens/Chats.tsx').split('END-TO-END').length, 2));
test('the line with the lock asks the rule', () => assert.match(src('src/chat/screens/Chats.tsx'), /hasLock\(msg\.enc, msg\.plain\) \? [^\n]*END-TO-END/));
test('looking ends', () => { assert.equal(again(null, 4), true); assert.equal(again(null, 5), false); assert.equal(again('k', 1), false); });
