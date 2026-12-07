import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { forDisk } from '../src/lib/diskMsgs';

test('the opened words of a Sealed message are not saved; the message itself is', () => {
  assert.deepEqual(forDisk({ id: 'a', enc: { v: 3 }, plain: 'secret' } as any), { id: 'a', enc: { v: 3 } });
  for (const m of [{ id: 'b', enc: { v: 2 }, plain: 'x' }, { id: 'c', text: 'x' }, { id: 'd', enc: { v: 3 } }] as any[]) assert.equal(forDisk(m), m);
  const s = readFileSync('src/chat/useChat.ts', 'utf8'); assert.match(s, /v\.slice\(-200\)\.map\(forDisk\)/);
});
test('what loaded before the engine was ready is opened once it is', () => assert.match(readFileSync('src/chat/screens/Chats.tsx', 'utf8'), /setV3Ready\(!!ok\); if \(ok && same\(at\)\) chat\.openSealed\(id\)/));
test('Android backs nothing up, and the secure-store rules, which keep the message database out, stay on', () => {
  const c = JSON.parse(readFileSync('app.json', 'utf8')).expo; assert.equal(c.android.allowBackup, false);
  const p = c.plugins.find((x: any) => x === 'expo-secure-store' || x?.[0] === 'expo-secure-store'); assert.ok(p); assert.notEqual((Array.isArray(p) ? p[1] : undefined)?.configureAndroidBackup, false);
});
test('sealed messages open without a connection, and a whole chat asks the server for new keys once', () => {
  const m = readFileSync('src/chat/sealed/machine.ts', 'utf8'), u = readFileSync('src/chat/useChat.ts', 'utf8');
  assert.match(m, /if \(!synced\) await syncSealed\(\)\.catch\(\(\) => \{\}\)/); assert.match(u, /if \(!synced && S\.sealedReadyFor\(me\)\) \{ await S\.syncSealed\(\)\.catch\(\(\) => \{\}\); synced = true; \}/);
});
