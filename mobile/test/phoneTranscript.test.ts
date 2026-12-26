import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { bestOf } from '../src/lib/phoneTranscriptCore';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('best result: top alternative, trimmed; bad confidence dropped', () => {
  assert.deepEqual(bestOf([{ transcript: ' namaste ', confidence: 0.9 }, { transcript: 'x' }]), { text: 'namaste', confidence: 0.9 });
  assert.deepEqual(bestOf([{ transcript: 'hi', confidence: -1 }]), { text: 'hi', confidence: null }); assert.equal(bestOf([]), null); assert.equal(bestOf(undefined), null);
});
test('on-device only, copy deleted, behind features.phoneTranscripts with server fallback', () => {
  const l = __RFS(new URL('../src/lib/phoneTranscript.ts', import.meta.url), 'utf8'); assert.match(l, /requiresOnDeviceRecognition: true/); assert.match(l, /deleteAsync\(to/);
  const m = __RFS(new URL('../src/chat/MsgExtras.tsx', import.meta.url), 'utf8'); assert.match(m, /phoneTranscripts === true\) && !!uri/); assert.match(m, /viaServer\(\)/);
});
