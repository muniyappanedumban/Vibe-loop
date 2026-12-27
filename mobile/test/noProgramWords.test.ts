// Owner 28 Dec (LV-G21): no other company's model or program names on RAJI's screens, nor in the admin RAJI page's own text.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { PROGRAM_WORDS, PLAIN_PROGRAMS } from '../src/lib/lexicon';

const rx = new RegExp(`['"\`][^'"\`\\n]*\\b(${PROGRAM_WORDS.map(w => w.replace('.', '\\.')).join('|')})\\b`, 'i');
const strip = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, '').split('\n').filter(l => !/^\s*\/\//.test(l) && !/require\(/.test(l)).join('\n');

test("RAJI's own screens name no model or program", () => {
  const dir = new URL('../src/screens/', import.meta.url);
  const files = readdirSync(dir).filter(f => /^(Rji|Raji|rji)/.test(f));
  assert.ok(files.length >= 15);
  for (const f of files) { const m = strip(readFileSync(new URL(f, dir), 'utf8')).match(rx); assert.equal(m, null, `${f}: ${m?.[0]}`); }
});

test('the admin RAJI page shows plain labels; the lexicon keeps the old and new names', () => {
  const m = strip(readFileSync(new URL('../../admin/src/pages/RjiAi.tsx', import.meta.url), 'utf8')).match(rx); assert.equal(m, null, m?.[0]);
  assert.equal(Object.keys(PLAIN_PROGRAMS).length, 6);
  for (const v of Object.values(PLAIN_PROGRAMS)) assert.equal(v.match(new RegExp(PROGRAM_WORDS.join('|'), 'i')), null);
});
