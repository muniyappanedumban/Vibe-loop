// Owner's phone, 14 Dec: asking again for a permission that is already given made the app pause and resume on Android.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { askPlace } from '../src/lib/placePerm.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

test('a given permission is never asked for again; a missing one is asked once', async () => {
  let asked = 0; const api = (granted: boolean) => ({ getForegroundPermissionsAsync: async () => ({ granted }), requestForegroundPermissionsAsync: async () => { asked++; return { granted: true, status: 'granted' }; } });
  assert.equal((await askPlace(api(true))).granted, true); assert.equal(asked, 0);
  assert.equal((await askPlace(api(false))).status, 'granted'); assert.equal(asked, 1);
  const broken = { getForegroundPermissionsAsync: async () => { throw new Error('x'); }, requestForegroundPermissionsAsync: async () => ({ granted: false }) };
  assert.equal((await askPlace(broken)).granted, false);
});

test('no screen asks the phone directly', () => {
  const walk = (d: string): string[] => readdirSync(d).flatMap(n => { const p = d + '/' + n; return statSync(p).isDirectory() ? walk(p) : /\.tsx?$/.test(n) ? [p] : []; });
  const root = new URL('../src', import.meta.url).pathname;
  const bad = walk(root).filter(f => !f.endsWith('lib/placePerm.ts') && __RFS(f, 'utf8').includes('requestForegroundPermissionsAsync('));
  assert.deepEqual(bad, []);
});
