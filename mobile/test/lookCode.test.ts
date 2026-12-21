import { test } from 'node:test';
import assert from 'node:assert/strict';
test('look code: round trip, and junk is refused', async () => {
  const { lookCode, readLookCode } = await import('../src/theme/lookCode');
  const a = { text: 'l', contrast: true, icons: 'bold', corners: 'square', colours: 'safe', reading: true } as any;
  assert.deepEqual(readLookCode(lookCode(a)), a);
  assert.equal(readLookCode('hello'), null); assert.equal(readLookCode('LV1.zz.-.r.o.n.-'), null);
});
