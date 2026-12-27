// 28 Dec (vibeloop13): the Models and engines page has a group for the camera packs, the Indian models and the voices; still one route, still read-only.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');

test('the page shows the camera packs, the Indian models and the voices as groups of the same table', () => {
  const s = read('../src/pages/ModelsEngines.tsx');
  assert.match(s, /\['camera', 'Files for the camera'\], \['indian', 'Indian languages'\], \['voices', 'Voices'\]/);
  assert.equal((s.match(/useApi</g) ?? []).length, 1, 'one route'); assert.ok(!/api\.(put|post|del|patch)\(/.test(s), 'the page must not write');
  const b = read('../../backend/app/models_engines.py');
  assert.match(b, /"camera": "[a-z]+", "indian": "switchdesk", "voices": "switchdesk"/);
  for (const g of ['camera', 'indian', 'voices']) assert.ok(b.includes(`group="${g}"`), g + ' rows come from the server');
});
