// Owner, 15 Dec 2026: people read VibeMap, no other map name. Only MapCredit writes the licence line, behind its "i", and never on an empty page.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs'; import { join } from 'node:path';
import { addressLink } from '../src/lib/raji';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const SRC = new URL('../src/', import.meta.url).pathname; const walk = (d: string): string[] => readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(join(d, e.name)) : /\.tsx?$/.test(e.name) ? [join(d, e.name)] : []);
test('no screen names another map outside a comment', () => {
  const bad = walk(SRC).filter(f => !f.endsWith('MapCredit.tsx') && __RFS(f, 'utf8').split('\n').some(l => !/^\s*(\/\/|\*|\/\*)/.test(l) && /openstreetmap/i.test(l.replace(/\/\/ .*$/, '')))); assert.deepEqual(bad, []);
});
test('the credit shows only beside data, and an address opens the phone\'s own map', () => {
  assert.match(__RFS(join(SRC, 'screens/Travel.tsx'), 'utf8'), /<MapCredit show=\{!!parts\.length/); assert.equal(addressLink('android', 'MG Road, Kochi'), 'geo:0,0?q=MG%20Road%2C%20Kochi');
});
