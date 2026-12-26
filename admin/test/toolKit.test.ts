import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { TOOLS } from '../src/toolKit.ts';
const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
test('every tool has real switches with plain names, once, and a page the admin has', () => {
  const app = read('../src/App.tsx'); const said = { ...JSON.parse(read('../../backend/app/data/feature_inventory.json')), ...JSON.parse(read('../../backend/app/data/switch_lines.json')) };
  const keys = TOOLS.flatMap(t => t.keys); assert.equal(new Set(keys).size, keys.length);
  for (const k of keys) assert.ok(said[k]?.name, k);
  for (const t of TOOLS) assert.ok(app.includes(`['${t.page}', '`), t.page);
});
