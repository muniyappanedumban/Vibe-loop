// LiveCamera: no hook may come after an early return (granting the camera crashed the screen). Static check, not a render test.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
test('LiveCamera calls every hook before its first early return', () => {
  const src = readFileSync(new URL('../src/chat/screens/Parity.tsx', import.meta.url), 'utf8');
  const body = src.slice(src.indexOf('export function LiveCamera')).split(/\nexport /)[0];
  const ret = body.indexOf('if (!Cam) return');
  assert.ok(ret > 0);
  assert.equal(/\buse[A-Z]\w*(<[^(]*>)?\(/.test(body.slice(ret)), false);
});
