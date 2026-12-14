// R171 editor presets: what NewPost takes from "Use as template" ({sound?, speed?, look?}), strictly, behind flicksTemplate.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { readPreset, startSpeed, PRESET_SPEEDS } from '../src/lib/editorPreset.ts';

const KEYS = ['none', 'warm', 'cool', 'vintage'];

test('only the agreed speeds, an offered look and a plain sound id are taken', () => {
  assert.deepEqual(readPreset({ sound: { id: 'snd_12' }, speed: 1.5, look: { lensId: 'warm', filterId: 'x', params: { a: 1 } } }, KEYS), { speed: 1.5, lens: 'warm', soundId: 'snd_12' });
  for (const s of PRESET_SPEEDS) assert.equal(readPreset({ speed: s }, KEYS).speed, s);
  assert.deepEqual(readPreset({ speed: 3 }, KEYS), {}); assert.deepEqual(readPreset({ speed: '1.5' }, KEYS), {});
  assert.deepEqual(readPreset({ look: { lensId: 'madeup' } }, KEYS), {});          // not offered on this server
  assert.deepEqual(readPreset({ look: { lensId: 'none' } }, KEYS), {});            // "none" is no look to take
  assert.deepEqual(readPreset({ sound: { id: '../x' } }, KEYS), {});
  for (const bad of [null, undefined, 'x', 7, [], { look: 'warm' }, { sound: 'snd_1' }]) assert.deepEqual(readPreset(bad, KEYS), {});
});

test('a new clip starts at the preset speed only when it is a video', () => {
  assert.equal(startSpeed({ speed: 2 }, 'video'), 2); assert.equal(startSpeed({ speed: 2 }, 'image'), 1); assert.equal(startSpeed({}, 'video'), 1);
});

test('NewPost reads the preset only while flicksTemplate is exactly true, and never puts a photo-only look on a video', () => {
  const src = readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8');
  assert.match(src, /features as any\)\.flicksTemplate === true/);
  assert.match(src, /templateOn \? readPreset\(route\?\.params\?\.preset, lenses\.map\(l => l\.key\)\) : \{\}/);
  assert.match(src, /speed: startSpeed\(presetRef\.current, first\?\.file\.kind\)/);
  assert.match(src, /lookTaken\.current === from \|\| !offeredFor\(preset\.lens, local\?\.kind\)/);   // once per template, never a photo-only look on a video
});
