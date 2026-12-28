// Owner phone fault 29 Dec, lane 6: the colour cover is a small tile and a soft theme-based wash, never the hard purple gradient.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { coverLook, COVER_TILE } from '../src/lib/coverLook';
import { STORY_GROUND, STORY_PREVIEW } from '../src/theme/tokens';

const src = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const sat = (c: string) => Number(/,(\d+)%/.exec(c)![1]);
const light = (c: string) => Number(/%,(\d+)%/.exec(c)![1]);

test('the cover wears the shared STORY_GROUND tokens for light, dark and glass', () => {
  for (const m of ['light', 'dark', 'glass'] as const) { const k = coverLook(m); assert.deepEqual(k.colors, STORY_GROUND[m].colors, m); assert.equal(k.ink, STORY_GROUND[m].ink, m); assert.equal(k.blur, STORY_GROUND[m].blur); }
  assert.ok(coverLook('glass').line && !coverLook('light').line, 'only glass has the hairline edge');
  assert.equal(COVER_TILE.h, STORY_PREVIEW.height); assert.equal(COVER_TILE.radius, STORY_PREVIEW.radius);
  assert.doesNotMatch(src('../src/lib/coverLook.ts'), /hsla?\(/, 'no colours of its own');
});

test('Media paints the theme cover and the Create page shows it as a small tile', () => {
  const lens = src('../src/components/Lens.tsx');
  assert.doesNotMatch(lens, /hsl\(\$\{hue\},42%/); assert.ok(lens.includes('coverLook(skyMode(') && lens.includes('GlassBlur'));
  const st = src('../src/screens/Studio.tsx');
  assert.ok(st.includes('h={COVER_TILE.h} radius={COVER_TILE.radius}') && !st.includes('coverBtn'));
  assert.ok(COVER_TILE.h <= 140 && COVER_TILE.w <= 200); assert.ok(!st.includes('change_cover_colour'), 'no hue button: the ground is the theme');
  assert.ok(st.includes('color: coverInk.ink'), 'words on the cover take the theme ink');
});
