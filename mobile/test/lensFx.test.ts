// Owner 2 Dec (R52): Movie, Slow Zoom, Soft Blur, Portrait Blur, added once, OFF until the admin allows them.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { lensFx, NEW_LENSES, PORTRAIT_WINDOW, ZOOM, offeredFor } from '../src/lib/lensFx';
import { LOOKS, forKind } from '../src/lib/newLooks';
const lens = fs.readFileSync(new URL('../src/components/Lens.tsx', import.meta.url), 'utf8');
const keys = [...lens.matchAll(/\{ key: '([a-z]+)'/g)].map(m => m[1]);
test('each new look is a lens once, and no look the owner named is added twice', () => {
  for (const k of NEW_LENSES) assert.equal(keys.filter(x => x === k).length, 1, k);
  assert.equal(new Set(keys).size, keys.length, 'a lens key appears twice');
  for (const k of ['cinematic', 'portrait', 'vintage']) assert.ok(keys.includes(k), `${k} already exists and is reused`);
});
test('the server knows every new look and starts them OFF', () => {
  const v2 = fs.readFileSync(new URL('../../backend/app/v2common.py', import.meta.url), 'utf8');
  const ua = fs.readFileSync(new URL('../../backend/app/user_app.py', import.meta.url), 'utf8');
  for (const k of NEW_LENSES) { assert.match(v2, new RegExp(`[,"]${k}[,"]`), k); assert.match(ua, new RegExp(`"${k}"`), k); }
  assert.match(ua, /"Allowed lenses", "multi", LENSES_ON, True, options=LENSES\)/);
});
test('what each look does to the media', () => {
  assert.deepEqual(lensFx('none'), {}); assert.deepEqual(lensFx('movie'), {}); assert.deepEqual(lensFx(undefined), {});
  assert.ok(lensFx('softblur').blur! > 0 && !lensFx('softblur').portrait);
  assert.ok(lensFx('portraitblur').portrait && lensFx('portraitblur').blur! > lensFx('softblur').blur!);
  assert.equal(lensFx('zoomin').zoom, true); assert.ok(ZOOM.to > ZOOM.from && ZOOM.to <= 1.2);
  assert.ok(PORTRAIT_WINDOW.left + PORTRAIT_WINDOW.width <= 1 && PORTRAIT_WINDOW.top + PORTRAIT_WINDOW.height <= 1);
});
test('photos and videos draw the looks; Slow Zoom stops when motion is reduced', () => {
  const em = fs.readFileSync(new URL('../src/components/EditedMedia.tsx', import.meta.url), 'utf8');
  assert.match(em, /blurRadius=\{fx\.blur\}/); assert.match(em, /fx\.portrait \?/); assert.match(em, /<SlowZoom on=\{!!fx\.zoom\}>/);
  const sz = fs.readFileSync(new URL('../src/components/SlowZoom.tsx', import.meta.url), 'utf8');
  assert.match(sz, /if \(!on \|\| rm\) \{ v\.setValue\(0\); return; \}/); assert.match(sz, /return \(\) => loop\.stop\(\)/);
  const vc = fs.readFileSync(new URL('../src/components/VideoClip.tsx', import.meta.url), 'utf8');
  assert.match(vc, /<SlowZoom on=\{!!lensFx\(lens\)\.zoom\}>/); assert.match(lens, /<SlowZoom on=\{!!fx\.zoom\}><LookPic lens=\{lens\}/);
});
test('the zoom stays inside the frame: every frame it sits in clips (vibeloop4 MED)', () => {
  const em = fs.readFileSync(new URL('../src/components/EditedMedia.tsx', import.meta.url), 'utf8');
  const vc = fs.readFileSync(new URL('../src/components/VideoClip.tsx', import.meta.url), 'utf8');
  assert.match(em, /borderRadius: radius, overflow: 'hidden'/); assert.match(vc, /height: h, backgroundColor: '#000', overflow: 'hidden'/);
  assert.match(lens, /height: h, borderRadius: radius, overflow: 'hidden'/);
});
test('blur looks are offered for photos only, never promised on a video (vibeloop4 NIT)', () => {
  assert.equal(offeredFor('softblur', 'video'), false); assert.equal(offeredFor('portraitblur', 'video'), false);
  assert.equal(offeredFor('softblur', 'image'), true); assert.equal(offeredFor('zoomin', 'video'), true); assert.equal(offeredFor('movie', undefined), true);
  const ed = fs.readFileSync(new URL('../src/components/MediaEditor.tsx', import.meta.url), 'utf8');
  assert.match(ed, /const presetOk = \(f: string\) => offeredFor\(f, it\?\.file\.kind\) &&/); assert.match(ed, /const filters = LENSES\.filter\([^\n]*offeredFor\(l\.key, it\?\.file\.kind\)\);/);
  assert.equal((ed.match(/presetOk\(p\.filter\)/g) ?? []).length, 2, 'the admin’s presets and the person’s own ones ask the same rule');
  assert.match(ed, /<LookPicker [^\n]*kind=\{it\.file\.kind === 'video' \? 'video' : 'photo'\}/);
  for (const l of LOOKS) assert.equal(forKind(l, 'video'), l.fx !== 'blur' && l.fx !== 'portrait', l.key);
  assert.match(fs.readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8'), /lenses\.filter\(l => offeredFor\(l\.key, local\?\.kind\)\)/);
});
