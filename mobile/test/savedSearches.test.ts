import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { normSearch, isSaved } from '../src/lib/savedSearches';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('ONE LIST 923: saved searches normalise like the server', () => {
  assert.equal(normSearch('  Filter   Coffee '), 'filter coffee'); assert.equal(normSearch('x'.repeat(80)).length, 60); assert.equal(normSearch('   '), '');
  assert.equal(isSaved([{ q: 'filter coffee' }], 'FILTER coffee'), true); assert.equal(isSaved([{ q: 'a' }], ''), false);
});
test('Search shows saving only when the admin switched savedSearches on', () => {
  assert.match(__RFS('src/screens/Connect.tsx', 'utf8'), /features\.savedSearches === true/);
});
