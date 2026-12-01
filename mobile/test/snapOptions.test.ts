import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { snapOptions } from '../src/chat/snapOptions.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('nothing picked: nothing sent, the server decides', () => assert.deepEqual(snapOptions(true, null, 'once'), {}));
test('only the picked options are sent', () => { assert.deepEqual(snapOptions(true, 5, 'once'), { showSec: 5 }); assert.deepEqual(snapOptions(true, null, 'many'), { replay: 'many' }); });
test('snaps off: a plain file carries no Zap options', () => assert.deepEqual(snapOptions(false, 5, 'many'), {}));
test('camera sends size 0 so the outbox measures the file (a fixed size uploads a truncated photo)', () => {
  const s = __RFS(new URL('../src/chat/screens/Parity.tsx', import.meta.url), 'utf8'); const l = s.split('\n').filter(x => x.includes('name: `snap-'));
  assert.equal(l.length, 1); assert.match(l[0], /size: 0 \}/); assert.match(l[0], /snapOptions\(/);
});
