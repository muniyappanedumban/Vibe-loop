// R90: dates with a time are typed DD-MM-YYYY HH:MM; the server's values don't change.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs';
import { parseWhen, toIsoDate, showIsoDate } from '../src/lib/whenField.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const at = (...a: [number, number, number, number, number]) => new Date(...a).getTime();
test('Indian order, with and without a time', () => { assert.equal(parseWhen('24-12-2026 19:05', 18), at(2026, 11, 24, 19, 5)); assert.equal(parseWhen(' 24-12-2026 ', 9), at(2026, 11, 24, 9, 0)); assert.equal(parseWhen('24-12-2026 0:00', 18), at(2026, 11, 24, 0, 0)); });
test('the older order still works', () => assert.equal(parseWhen('2026-12-24 08:30', 18), at(2026, 11, 24, 8, 30)));
for (const v of ['', '24/12/2026', '31-02-2026', '12-24-2026', '24-12-2026 24:00', '24-12-2026 10:60', 'tomorrow']) test(`not taken: ${v}`, () => assert.ok(Number.isNaN(parseWhen(v, 18))));
test('date only: ISO to the server, Indian on screen', () => { assert.equal(toIsoDate('05-01-2026'), '2026-01-05'); assert.equal(toIsoDate('31-04-2026'), null); assert.equal(toIsoDate('05-01-2026 10:00'), null); assert.equal(showIsoDate('2026-01-05'), '05-01-2026'); assert.equal(showIsoDate(''), ''); });
test('no screen asks for YYYY-MM-DD', () => {
  const src = new URL('../src/', import.meta.url); const bad = (readdirSync(src, { recursive: true }) as string[]).filter(f => f.endsWith('.tsx') && /\$t\([^)]*YYYY-MM-DD|format 20\d\d-/.test(__RFS(new URL(f, src), 'utf8')));
  assert.deepEqual(bad, []);
});
