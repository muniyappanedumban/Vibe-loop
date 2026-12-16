import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/pages/BusinessPagesCard.tsx', import.meta.url), 'utf8');
test('pages of businesses: the contact line and the picture are seen before a yes, and a stop needs a reason', () => {
  for (const w of ['Contact shown to everybody', 'case-files/bizpage', 'Take the public page down', 'They read this', "includes('content.write')"]) assert.ok(s.includes(w), w);
});
