import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { BEAUTY_LOOKS, FRAG, bakeSize, MAX_SIDE } from '../src/lib/beautyCore';
test('three looks, each with a shader that samples the photo', () => { assert.deepEqual(BEAUTY_LOOKS.map(b => b.key), ['smooth', 'portrait', 'facelight']); for (const b of BEAUTY_LOOKS) assert.match(FRAG[b.key], /texture2D\(t,uv\)/); });
test('bake size keeps the shape and caps the long side', () => { assert.deepEqual(bakeSize(4000, 3000), { w: MAX_SIDE, h: 1536 }); assert.deepEqual(bakeSize(1080, 1350), { w: 1080, h: 1350 }); assert.deepEqual(bakeSize(0, 5), { w: 0, h: 0 }); });
test('editor shows the looks only behind features.beautyFilters, for photos, and the tray swaps the baked file in', () => {
  const e = readFileSync(new URL('../src/components/MediaEditor.tsx', import.meta.url), 'utf8'); assert.match(e, /beautyFilters === true\) && !!onBaked/); assert.match(e, /it\?\.file\.kind === 'image'/);
  assert.match(readFileSync(new URL('../src/components/MediaTray.tsx', import.meta.url), 'utf8'), /onBaked=\{\(id, f\) => putArt\(tray, id, f,/);
  assert.match(readFileSync(new URL('../src/lib/artTray.ts', import.meta.url), 'utf8'), /tray\.replace\(id, await madeFile\(f\)\)/);
});
