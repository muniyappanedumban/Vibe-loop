// Owner phone fault 29 Dec, lane 6: the colour cover is a small tile and a soft theme-based wash, never the hard purple gradient.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { coverLook, COVER_TILE } from '../src/lib/coverLook';

const src = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const sat = (c: string) => Number(/,(\d+)%/.exec(c)![1]);
const light = (c: string) => Number(/%,(\d+)%/.exec(c)![1]);

test('the cover follows light, dark and glass and is never a hard saturated gradient', () => {
  const l = coverLook(280, 'light'), d = coverLook(280, 'dark'), g = coverLook(280, 'glass');
  assert.ok(light(l.colors[0]) >= 85 && l.ink === '#0E1838', 'light: pale ground, dark words');
  assert.ok(light(d.colors[0]) <= 20 && d.ink === '#FFFFFF', 'dark: deep ground, white words');
  assert.ok(g.colors[0].startsWith('hsla(') && g.line, 'glass: translucent wash with a hairline edge');
  for (const k of [l, d, g]) { for (const c of k.colors) assert.ok(sat(c) <= 45, c); assert.ok(Math.abs(light(k.colors[0]) - light(k.colors[1])) <= 10, 'two stops close together'); }
  assert.equal(coverLook(-80, 'light').colors[0], coverLook(280, 'light').colors[0]);
});

test('Media paints the theme cover and the Create page shows it as a small tile', () => {
  const lens = src('../src/components/Lens.tsx');
  assert.doesNotMatch(lens, /hsl\(\$\{hue\},42%/); assert.ok(lens.includes('coverLook(hue, skyMode('));
  const st = src('../src/screens/Studio.tsx');
  assert.ok(st.includes('h={COVER_TILE.h} radius={COVER_TILE.radius}') && !st.includes('coverBtn'));
  assert.ok(COVER_TILE.h <= 140 && COVER_TILE.w <= 200);
  assert.ok(st.includes('color: coverInk.ink'), 'words on the cover take the theme ink');
});
