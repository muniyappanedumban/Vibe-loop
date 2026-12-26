import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { PARTS, PART_NAMES } from '../src/rjiParts.ts';

test('every part of RAJI that asks our model can be given its own model', () => {
  const dir = new URL('../../backend/app/', import.meta.url);
  const asks = readdirSync(dir).filter(f => f.endsWith('.py') && f !== 'rji_models.py' && /rji_models\.generate\(\w|from \.rji_models import generate/.test(readFileSync(new URL(f, dir), 'utf8'))).map(f => f.slice(0, -3).replace(/^rji_/, ''));
  assert.ok(asks.length > 15, String(asks.length));
  assert.deepEqual(asks.filter(p => !PARTS.includes(p)), []);
  assert.deepEqual(PARTS.filter(p => !asks.includes(p)), []);      // and nothing in the list that does nothing
  for (const p of PARTS) assert.ok(PART_NAMES[p].length > 3);
});
