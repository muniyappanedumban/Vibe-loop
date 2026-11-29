import { test } from 'node:test';
import assert from 'node:assert/strict';
import { momentTrim as M } from '../src/lib/trim.ts';
test('a moment never shows what the author cut', () => {
  for (const [e, t, z, a, b] of [[null, 5, null, 5, 0], [null, 5, 9, 5, 9], [{ trimStart: 10, trimEnd: 20 }, 0, 60, 10, 20], [{ trimStart: 10, trimEnd: 20 }, 12, 15, 12, 15], [{ trimStart: 10, trimEnd: 20 }, 25, 30, 10, 20], [{ trimStart: 10, trimEnd: 20 }, 20, null, 10, 20],
    [{ trimStart: 10, trimEnd: 0 }, 3, 5, 10, 0], [{ trimStart: 10 }, 12, 11, 12, 0], [{ trimEnd: 20 }, 5, 40, 5, 20], [null, NaN, NaN, 0, 0], [null, -4, 2, 0, 2], [{ trimStart: 10, trimEnd: 20 }, '0', '99', 10, 20]] as any[]) assert.deepEqual(M(e, t, z), { trimStart: a, trimEnd: b }, JSON.stringify([e, t, z]));
  let s = 3; const r = () => (s = (s * 16807) % 2147483647) % 60; for (let i = 0; i < 5000; i++) { const ta = r(), tb = ta + 1 + r(), g = M({ trimStart: ta, trimEnd: tb }, r(), r()); assert.ok(g.trimStart >= ta && g.trimEnd <= tb && g.trimEnd > g.trimStart, JSON.stringify([ta, tb, g])); }
});
