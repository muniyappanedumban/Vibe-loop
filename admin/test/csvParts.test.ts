import { test } from 'node:test';
import assert from 'node:assert/strict';
import { csvParts } from '../src/csvParts.ts';

test('a small file stays whole, a big one is cut between rows and keeps its first line', () => {
  assert.deepEqual(csvParts('key,text\na,b'), ['key,text\na,b']);
  const rows = Array.from({ length: 50 }, (_, i) => `k${i},"line one\nline, two ""${i}"""`); const parts = csvParts(['key,text', ...rows].join('\n'), 200);
  assert.ok(parts.length > 3 && parts.every(p => p.startsWith('key,text\n') && (p.split('"').length - 1) % 2 === 0));
  assert.deepEqual(parts.flatMap(p => p.slice('key,text\n'.length).split(/\n(?=k\d)/)), rows);
});
