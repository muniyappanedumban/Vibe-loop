// Owner (row 557): rupees only. No other currency in the app, the admin, the website or the server.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readdirSync, readFileSync } from 'node:fs'; import { join } from 'node:path';
const files = (d: string): string[] => readdirSync(d, { withFileTypes: true }).flatMap(e => (e.name === 'node_modules' || e.name === 'dist' || e.name === '__pycache__' ? [] : e.isDirectory() ? files(join(d, e.name)) : /\.(tsx?|py)$/.test(e.name) ? [join(d, e.name)] : []));
test('rupees only', () => {
  const all = ['src', '../admin/src', '../web/src', '../backend/app'].flatMap(d => { try { return files(d); } catch { return []; } }); assert.ok(all.length > 400);
  const found = all.filter(f => /['"](USD|EUR|GBP|AED|SGD)['"]/.test(readFileSync(f, 'utf8'))); assert.deepEqual(found, []);
});
