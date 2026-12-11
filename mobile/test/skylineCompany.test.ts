import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const s = readFileSync('src/screens/BusinessPage.tsx', 'utf8');
test('CompanyPageCard: Skyline profile card while ON, today\'s Card while OFF', () => {
  const body = s.slice(s.indexOf('export function CompanyPageCard('));
  assert.match(body, /const sky = useSkyline\('glow'\)/);
  assert.match(body, /if \(sky\) return [\s\S]*?<SkylineProfileCard sky=\{sky\}/);
  assert.match(body, /return <Card style=\{\{ marginBottom: 8 \}\}>/);
  assert.ok(body.indexOf('const sky') < body.indexOf('if (sky) return'));
});
