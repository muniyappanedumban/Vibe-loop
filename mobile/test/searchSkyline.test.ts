import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { searchLook } from '../src/lib/searchSkyline';

test('searchLook is null while Skyline is OFF', () => {
  assert.equal(searchLook(null as any), null);
});

test('searchLook reads pill, surface and card radius from the Skyline theme', () => {
  const sky: any = { c: { surface2: '#eef', ink: '#111', inkSoft: '#666' }, radius: { pill: 99, card: 20 }, space: { l: 16, md: 12 }, type: { body: { fontSize: 15 }, h3: { fontSize: 18 } }, font: { heading: 'Manrope' } };
  const s: any = searchLook(sky);
  assert.equal(s.bar.borderRadius, 99);
  assert.equal(s.bar.backgroundColor, '#eef');
  assert.equal(s.card.borderRadius, 20);
  assert.equal(s.title.fontFamily, 'Manrope');
  assert.equal(s.icon, '#666');
});

test('SearchAll keeps today\'s look when Skyline is OFF', () => {
  const src = readFileSync(new URL('../src/screens/SearchAll.tsx', import.meta.url), 'utf8');
  assert.match(src, /useSkyline\('glow'\)/);
  assert.match(src, /sk \? sk\.input :/);
});

test('Drift and topic pages use the same Skyline look and keep today\'s when OFF', () => {
  for (const f of ['Discover', 'TopicPage']) {
    const src = readFileSync(new URL(`../src/screens/${f}.tsx`, import.meta.url), 'utf8');
    assert.match(src, /searchLook\(useSkyline\('glow'\)/, f);
  }
  const d = readFileSync(new URL('../src/screens/Discover.tsx', import.meta.url), 'utf8');
  assert.match(d, /sk \? sk\.bar : s\.search/);
});
