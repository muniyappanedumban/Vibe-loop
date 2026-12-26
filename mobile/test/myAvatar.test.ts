// My own avatar (myAvatar, OFF). No photo and no real face here: the neutral head of the file is changed, turned and put on a pretend photo, and must be found again.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { NAMES, MOST, START, SKINS, behindOf, checks, cleanQuality, cleanRecipe, drawMe, fromPhotos, plainWear, pull, step, type Ground } from '../src/lib/myAvatar.ts';
import { faceAddress, readFace } from '../src/engines/faceRules.ts';
const ROOT = new URL('../../', import.meta.url), at = (p: string) => new URL(p, ROOT), F: any = await import(at('backend/app/assets/eye/face_fit.mjs').href), T = F.template(JSON.parse(fs.readFileSync(at('backend/app/assets/eye/head.json'), 'utf8'))), WEAR = JSON.parse(fs.readFileSync(at('backend/app/data/avatar_wear.json'), 'utf8'));
/** A pretend photo of 1000 by 1000 of a head: turned by yaw, pitch and roll (degrees), `wide` of the picture. */
const photo = (p: ArrayLike<number>, yaw = 0, pitch = 0, roll = 0, size = 0.4) => { const [a, b, c] = [yaw, pitch, roll].map(d => (d * Math.PI) / 180), o = []; for (let i = 0; i < 468; i++) { let x = p[i * 3], y = p[i * 3 + 1], z = p[i * 3 + 2]; [y, z] = [y * Math.cos(b) - z * Math.sin(b), y * Math.sin(b) + z * Math.cos(b)]; [x, z] = [x * Math.cos(a) + z * Math.sin(a), z * Math.cos(a) - x * Math.sin(a)]; [x, y] = [x * Math.cos(c) - y * Math.sin(c), x * Math.sin(c) + y * Math.cos(c)]; const k = size / 15; o.push({ x: 0.5 + x * k, y: 0.5 - y * k, z: -z * k }); } return o; };
const some = (n: number) => { let s = n * 9301 + 7; const r = () => (s = (s * 9301 + 49297) % 233280) / 233280; return Object.fromEntries(NAMES.map(k => [k, Math.round((r() - 0.5) * 8)])); };

test('the names of the steps are the same on the phone, in the page and on the server', () => {
  assert.deepEqual([...F.NAMES], [...NAMES]); assert.equal(F.MOST, MOST); const py = fs.readFileSync(at('backend/app/my_avatar.py'), 'utf8'), shape = py.slice(py.indexOf('class Shape'), py.indexOf('class Recipe')); assert.deepEqual([...shape.matchAll(/(\w+): int = Step/g)].map(m => m[1]), [...NAMES]);
});
test('a neutral face gives no steps, however it is turned', () => {
  for (const [y, p, r] of [[0, 0, 0], [20, 0, 0], [-25, 10, 0], [0, -15, 12]]) { const on = F.lay(T, photo(T.p, y, p, r), 1000, 1000); assert.ok(Math.abs(Math.abs(on.yaw) - Math.abs(y)) < 4 && Math.abs(Math.abs(on.pitch) - Math.abs(p)) < 2, JSON.stringify([y, p, on.yaw, on.pitch])); for (const [n, v] of Object.entries(F.coarse(F.steps(T, on.p)))) assert.ok(Math.abs(v as number) <= 1, `${n} ${v}`); }
});
test('a changed face is found again to about one step, also from three photos', () => {
  for (let n = 1; n < 6; n++) { const want = some(n), p = F.shaped(T, want), one = F.lay(T, photo(p, 8, 0, 5), 1000, 1000), got = F.coarse(F.steps(T, one.p)), off = NAMES.map(k => Math.abs((got as any)[k] - (want as any)[k])); assert.ok(off.reduce((a, b) => a + b, 0) / off.length < 1.5 && Math.max(...off) <= 4, `${n}: ${off}`);
    const three = [0, 25, -25].map(y => F.lay(T, photo(p, y), 1000, 1000)), all = F.coarse(F.together(T, three)); assert.ok(NAMES.reduce((a, k) => a + Math.abs((all as any)[k] - (want as any)[k]), 0) / NAMES.length < 1.5); }
});
test('the 3D head is whole for every shape, also with eyes and mouth moving', () => { for (const s of [{}, some(3), Object.fromEntries(NAMES.map(n => [n, 8])), Object.fromEntries(NAMES.map(n => [n, -8]))]) { const h = F.whole(T, F.shaped(T, s)); assert.equal(F.holes(h.f), 0); assert.ok([...h.p].every(Number.isFinite)); } });
test('a photo that can’t be used is refused with its reason, and never for a dark skin', () => {
  const ok = { faces: 1, px: 300, wide: 0.4, white: 0.8, eyeWhite: 0.6, yaw: 0, pitch: 0 }; assert.equal(F.refuse(ok), ''); assert.equal(F.refuse({ faces: 0 }), 'none'); assert.equal(F.refuse({ faces: 2 }), 'many'); assert.equal(F.refuse({ ...ok, px: 60 }), 'small'); assert.equal(F.refuse({ ...ok, wide: 0.05 }), 'small'); assert.equal(F.refuse({ ...ok, white: 0.1, eyeWhite: 0.1 }), 'dark'); assert.equal(F.refuse({ ...ok, yaw: 70 }), 'turned'); assert.equal(F.refuse({ ...ok, pitch: -40 }), 'turned');
  assert.equal(F.refuse({ ...ok, skin: 0.05 }), ''); assert.ok(!/skin|lum/.test(F.refuse.toString()));
});
test('the report is in words; one photo is never “good”, several from the sides can be', () => {
  const m = (yaw: number) => { const on = F.lay(T, photo(T.p, yaw), 1000, 1000); return { ...on, s: F.steps(T, on.p), white: 0.85, eyeWhite: 0.7, side: 0.05, px: 320 }; }, one = F.quality([m(0)]), three = F.quality([m(0), m(25), m(-25)]);
  assert.equal(one.word, 'fair'); assert.equal(three.word, 'good'); assert.equal(three.photos, 3); assert.equal(F.quality([{ ...m(0), white: 0.3, eyeWhite: 0.25 }]).word, 'weak'); assert.ok(cleanQuality(one) && cleanQuality(three)); assert.equal(cleanQuality({ ...one, word: 'exact' }), null); assert.equal(cleanQuality({ ...one, photos: 9 }), null);
});
test('photos of two different faces are noticed', () => { const m = (s: any, yaw = 0) => { const on = F.lay(T, photo(F.shaped(T, s), yaw), 1000, 1000); return { ...on, s: F.steps(T, on.p), white: 0.85, eyeWhite: 0.7, side: 0.05, px: 320 }; }; const a = Object.fromEntries(NAMES.map((n, i) => [n, i % 2 ? 5 : -5])), b = Object.fromEntries(NAMES.map((n, i) => [n, i % 2 ? -5 : 5])); for (let n = 1; n < 8; n++) assert.equal(F.quality([m(some(n)), m(some(n), 30), m(some(n), -30)]).mixed, undefined, `${n}`); assert.equal(F.quality([m(a), m(b)]).mixed, true); });
test('only a recipe passes: no points, no picture, no odd values', () => {
  const r = cleanRecipe({ shape: { wide: 99, jaw: 2.4, points: [1] }, skin: 'url(x)', hair: 'Wig', landmarks: [1], photo: 'data:', brows: 7, eyes: '#aabbcc' }); assert.deepEqual(Object.keys(r).sort(), Object.keys(START).sort()); assert.deepEqual(Object.keys(r.shape), [...NAMES]); assert.equal(r.shape.wide, 8); assert.equal(r.shape.jaw, 2); assert.equal(r.skin, SKINS[2]); assert.equal(r.hair, 'Short'); assert.equal(r.eyes, '#AABBCC'); assert.equal(r.brows, 1); assert.equal(Object.is(step(-0.2), 0), true);
  const was = { ...START, style: 'Clay' as const, extra: 'Earrings' as const, cloth: '#F08828' }, f = fromPhotos({ ...START, hair: 'Long', style: 'Comic', extra: 'Bindi', cloth: '#000000' }, was); assert.equal(f.hair, 'Long'); assert.equal(f.style, 'Clay'); assert.equal(f.extra, 'Earrings'); assert.equal(f.cloth, '#F08828');
});
test('messages of the page are checked', () => {
  const made = { t: 'made', r: { shape: { wide: 3 }, skin: '#C88860', hair: 'Bob', points: [1, 2, 3] }, q: { word: 'fair', light: 'good', angle: 'good', photos: 1 }, seen: { uneven: 0.01, eyes: 0, px: 300, more: 1 } }, m: any = readFace(JSON.stringify(made)); assert.equal(m.r().hair, 'Bob'); assert.ok(!('points' in m.r())); assert.deepEqual(m.seen, { uneven: 0.01, eyes: 0, px: 300 });
  assert.equal(readFace(JSON.stringify({ ...made, q: null })), null); assert.equal(readFace(JSON.stringify({ t: 'face', i: 7, why: '' })), null); assert.deepEqual(readFace('{"t":"face","i":1,"why":"<b>"}'), { t: 'face', i: 1, why: 'photo' }); assert.equal(readFace('{"t":"shot","d":"data:text/html;base64,AAAA"}'), null); assert.equal((readFace('{"t":"shot","d":"data:image/png;base64,AAAA"}') as any).d.length, 26);
  assert.deepEqual(readFace('{"t":"no","why":"x"}'), { t: 'no', why: 'files' }); assert.equal(readFace(JSON.stringify({ t: 'points', p: Array(5000).fill(1) })), null); assert.equal(readFace(4), null); assert.equal(faceAddress('https://a.b/'), 'https://a.b/eye?do=face');
});
test('the drawing: every choice can be drawn, layers can be left out, clothes never change the face', () => {
  const all = (p: any) => [...p.ground, ...p.back, ...p.body, ...p.front]; for (const hair of ['None', 'Short', 'Fade', 'Curls', 'Waves', 'Bob', 'Long', 'Bun', 'Headscarf', 'Turban'] as const) for (const beard of ['None', 'Stubble', 'Moustache', 'Beard'] as const) for (const glasses of ['None', 'Round', 'Square'] as const) for (const style of ['Soft', 'Clay', 'Comic'] as const) { const p = drawMe({ ...START, hair, beard, glasses, style, shape: some(4) as any }); assert.ok(p.front.length > 8 && all(p).every(x => !/NaN|undefined|Infinity/.test(x.d) && (x.f || x.s)), `${hair} ${beard}`); }
  const bare = drawMe(START); assert.equal(bare.ground.length, 0); for (const c of WEAR.clothes) for (const g of WEAR.grounds) { const p = drawMe(START, { clothes: c, ground: g }); assert.deepEqual(p.front, bare.front); assert.equal(p.ground.length, g.parts.length); }
  assert.notEqual(drawMe({ ...START, shape: { ...START.shape, wide: 6 } }).head, bare.head); assert.equal(pull('M1 2L-3-4Z', (x, y) => [x * 2, y]), 'M2 2L-6 -4Z');
});
test('nothing is put on by itself, and what is no longer offered is taken off', () => { assert.deepEqual(plainWear(WEAR), { clothes: null, ground: null }); assert.deepEqual(plainWear(WEAR, { clothes: 'silkRed', ground: 'gone' }), { clothes: 'silkRed', ground: null }); });
test('the checks say what is wrong and what to do', () => {
  const says = (k: string, ok: boolean) => `${k}:${ok}`, seen = { uneven: 0.01, eyes: 0, px: 400 }, by = (l: any[]) => Object.fromEntries(l.map(x => [x.key, x.ok])); const dark = { parts: [{ d: '', f: '#201018' }] } as unknown as Ground;
  assert.deepEqual(by(checks(START, { seen, holes: 0, behind: '#E8EEF7' }, says)), { even: true, eyes: true, holes: true, size: true, contrast: true }); assert.deepEqual(by(checks(START, { seen: { uneven: 0.2, eyes: -8, px: 100 }, holes: 3, behind: behindOf(dark) }, says)), { even: false, eyes: false, holes: false, size: false, contrast: false });
  assert.deepEqual(checks(START, {}, says).map(x => x.key), ['eyes', 'contrast']); assert.equal(checks(START, {}, says)[0].says, 'eyes:true'); assert.equal(behindOf(null), null);
});
test('the page is wired and honest', () => {
  const app = fs.readFileSync(at('mobile/App.tsx'), 'utf8'), gate = fs.readFileSync(at('mobile/src/lib/meGate.ts'), 'utf8'), me = fs.readFileSync(at('mobile/src/screens/MyAvatar.tsx'), 'utf8'), box = fs.readFileSync(at('mobile/src/engines/FaceBox.tsx'), 'utf8'); assert.ok(app.includes("MyAvatar: needs('myAvatar', MyAvatar)") && gate.includes("['MyAvatar', 'myAvatar']"));
  assert.ok(me.includes('It is a likeness, not a copy of your face.') && !/\bexact/i.test(me) && !/\bAI\b|\bmodel\b|\bengine\b/.test([...me.matchAll(/\$t\(K \+ '\w+', '([^']*)'/g)].map(m => m[1]).join(' '))); assert.ok(box.includes('mediaCapturePermissionGrantType="deny"') && !/uploadMedia/.test(box));
  const look = me.slice(me.indexOf('const photos = async'), me.indexOf('const keep =')); assert.ok(!/uploadMedia|call\(/.test(look), 'photos of the person are never sent');
});
