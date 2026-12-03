import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pinDiff, keyChangedWarning } from '../src/chat/keyPins';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const K = (c: string) => c.repeat(44).slice(0, 44);
test('row 427: first key trusted silently; a new key after that is a change; the same keys are not', () => {
  assert.deepEqual(pinDiff([], [K('a')]), { fresh: [K('a')], changed: false });
  assert.deepEqual(pinDiff([K('a')], [K('a')]), { fresh: [], changed: false });
  assert.deepEqual(pinDiff([K('a')], [K('b')]), { fresh: [K('b')], changed: true });
  assert.deepEqual(pinDiff([K('a')], [K('a'), K('c')]), { fresh: [K('c')], changed: true }, 'a new device is reported too');
});
test('the chat shows the warning when sending sees a changed key', () => {
  assert.match(keyChangedWarning('Aanya'), /Aanya’s security key changed/);
  assert.match(__RFS('src/chat/screens/Chats.tsx', 'utf8'), /if \(r\.keyChanged\) show\(keyChangedWarning\(/);
  assert.match(__RFS('src/chat/e2ee.ts', 'utf8'), /pinDiff\(pins, keys\)/);
});

test('R23 step 4: group device-change lines; first sight is quiet; adds and removals are both said', async () => {
  const { groupDeviceLines, unverifiedSenderNote } = await import('../src/chat/keyPins');
  const n = (id: string) => ({ a: 'Aanya', b: 'Bala' } as Record<string, string>)[id] ?? id;
  assert.deepEqual(groupDeviceLines({}, { a: ['d1'] }, n), []);
  assert.deepEqual(groupDeviceLines({ a: ['d1'] }, { a: ['d1', 'd2'] }, n), ['Aanya added a new device']);
  assert.deepEqual(groupDeviceLines({ a: ['d1', 'd2'], b: ['x'] }, { a: ['d1'], b: ['x', 'y', 'z'] }, n), ['Aanya removed a device', 'Bala added 2 new devices']);
  assert.deepEqual(groupDeviceLines({ a: ['d1'] }, { a: ['d1'] }, n), []);
  assert.match(unverifiedSenderNote('Aanya'), /device of Aanya you haven't checked/);
});
