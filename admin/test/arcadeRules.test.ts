import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
test('minutes a day: empty or 5 to 240', () => {
  const src = readFileSync(new URL('../src/pages/ArcadeRules.tsx', import.meta.url), 'utf8'); const body = /export const minutesOk = \(v: string\) => (.+);/.exec(src)![1]; const ok = new Function('v', `return ${body}`) as (v: string) => boolean;
  for (const v of ['', '5', '240']) assert.equal(ok(v), true, v); for (const v of ['4', '241', '1.5', 'x']) assert.equal(ok(v), false, v);
});
