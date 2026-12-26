// My own avatar (myAvatar, OFF). No photo and no real face here: the neutral head of the file is changed, turned and put on a pretend photo, and must be found again.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { CLOTHS, EYES, HAIR_COLOURS, LIPS, NAMES, MOST, START, SKINS, behindOf, isPickedCopy, levelOf, mustTake, toKeep, checks, cleanQuality, cleanRecipe, drawMe, fromPhotos, plainWear, pull, step, type Ground } from '../src/lib/myAvatar.ts';
import { faceAddress, readFace } from '../src/engines/faceRules.ts';
import { clearMine, forgetPicked } from '../src/lib/avatarFiles.ts';
import { createHash } from 'node:crypto';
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
  const was = { ...START, style: 'Clay' as const, extra: 'Earrings' as const, cloth: '#F08828' }, f = fromPhotos({ ...START, hair: 'Long', style: 'Comic', extra: 'Bindi', cloth: undefined }, was); assert.equal(f.hair, 'Long'); assert.equal(f.style, 'Clay'); assert.equal(f.extra, 'Earrings'); assert.equal(f.cloth, '#F08828'); assert.equal(fromPhotos({ cloth: '#112233' }, was).cloth, '#112233');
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
  const app = fs.readFileSync(at('mobile/App.tsx'), 'utf8'), gate = fs.readFileSync(at('mobile/src/lib/meGate.ts'), 'utf8'), me = fs.readFileSync(at('mobile/src/screens/MyAvatar.tsx'), 'utf8'), box = fs.readFileSync(at('mobile/src/engines/FaceBox.tsx'), 'utf8'), web = fs.readFileSync(at('mobile/src/engines/LockedPage.tsx'), 'utf8'); assert.ok(app.includes("MyAvatar: needs('myAvatar', MyAvatar)") && gate.includes("['MyAvatar', 'myAvatar']"));
  assert.ok(me.includes('It is a likeness, not a copy of your face.') && !/\bexact/i.test(me) && !/\bAI\b|\bmodel\b|\bengine\b/.test([...me.matchAll(/\$t\(K \+ '\w+', '([^']*)'/g)].map(m => m[1]).join(' '))); assert.ok(box.includes('<LockedPage') && !/\bcamera\b(?!,)/.test(box.slice(box.indexOf('<LockedPage'))) && web.includes("camera ? 'grantIfSameHostElseDeny' : 'deny'") && !/uploadMedia/.test(box + web));
  const look = me.slice(me.indexOf('const photos = async'), me.indexOf('const keep =')); assert.ok(!/uploadMedia|sendMine|call\(/.test(look), 'photos of the person are never sent'); assert.ok(/finally \{ forgetPicked\(list\)/.test(look), 'their copies go in every case');
  const edit = fs.readFileSync(at('mobile/src/screens/EditProfile.tsx'), 'utf8'), save = edit.indexOf('const save = async'); assert.ok(edit.indexOf('sendMine(') > save && !/sendMine/.test(me.slice(me.indexOf('const profile ='), me.indexOf('const hand ='))), 'the profile photo is sent with Save, not before');
  const c = fs.readFileSync(at('mobile/src/screens/Consents.tsx'), 'utf8'); assert.ok(c.includes("d === 'face' && x.acceptedVersion && !x.accepted") && me.includes('o.agreed || o.gave'), 'a yes to an older text can be taken back');
});
test('1: what came from photos keeps saying so, and names the row it began from', () => {
  const w = { clothes: null, ground: null }, q = { word: 'good', light: 'good', angle: 'good', photos: 3 } as const; assert.deepEqual(toKeep(START, w, 1, 'photo', 77, q), { recipe: START, wear: w, level: 1, was: 77, made: 'photo', own: true, quality: q });
  const later = toKeep(START, w, 1, 'photo', 78); assert.equal(later.made, 'photo'); assert.equal(later.was, 78); assert.ok(!('quality' in later)); assert.ok(!('own' in toKeep(START, w, 1, 'hand', null, q)));
  const s = { who: 'a', at: 5, photo: false }; assert.equal(mustTake(null, { who: 'a', at: null, agreed: false }), true); assert.equal(mustTake(s, { who: 'a', at: 5, agreed: true }), false); assert.equal(mustTake(s, { who: 'a', at: null, agreed: false }), true); assert.equal(mustTake(s, { who: 'a', at: 6, agreed: true }), true); assert.equal(mustTake(s, { who: 'b', at: 5, agreed: true }), true);
  assert.equal(mustTake({ ...s, photo: true }, { who: 'a', at: 5, agreed: false }), true); assert.equal(mustTake(s, { who: 'a', at: 5, agreed: false }), false);
});
test('2: the copies of picked photos and our own pictures go, and nothing else', () => {
  const cache = 'file:///data/user/0/app/cache/', gone: string[] = [], fs2 = { cache, drop: (u: string) => { gone.push(u); if (u.includes('broken')) throw new Error('x'); }, list: () => ['my-avatar-1.png', 'my-avatar.json', 'other.png'].map(name => ({ name, uri: cache + name })) };
  forgetPicked([{ uri: `${cache}ImagePicker/broken.jpg`, film: `${cache}moving-1.mp4` }, { uri: `${cache}ImagePicker/b.jpg` }, { uri: 'file:///storage/emulated/0/DCIM/c.jpg' }, { uri: 'content://media/4' }, { uri: `${cache}../files/d.jpg` }], fs2); assert.deepEqual(gone, [`${cache}ImagePicker/broken.jpg`, `${cache}moving-1.mp4`, `${cache}ImagePicker/b.jpg`]);
  gone.length = 0; clearMine(fs2); assert.deepEqual(gone, [`${cache}my-avatar-1.png`, `${cache}my-avatar.json`]); clearMine(null);
  assert.equal(isPickedCopy('file:///private/var/m/Library/Caches/ImagePicker/a.jpg', 'file:///var/m/Library/Caches/'), true); assert.equal(isPickedCopy('file:///x/a.jpg', ''), false);
});
test('3: it begins with a head that is offered', () => { assert.equal(levelOf(['standard']), 2); assert.equal(levelOf(['standard'], 1), 2); assert.equal(levelOf(['light'], 2), 1); assert.equal(levelOf(['light', 'standard'], 2), 2); assert.equal(levelOf(['light', 'standard']), 1); });
/** The real script both pages share, with a pretend phone cache and a pretend server. */
const shared = async (C: any, saved: Record<string, Uint8Array>, server: Record<string, Uint8Array>) => {
  const bag = new Map(Object.entries(saved)), asked: string[] = [], src = fs.readFileSync(at('backend/app/assets/eye/common.mjs'), 'utf8').replace(/^export /gm, ''), w: any = {};
  const make = new Function('document', 'location', 'window', 'parent', 'caches', 'fetch', 'console', `${src}\nreturn files;`), files = make({ getElementById: () => ({ textContent: JSON.stringify(C) }), referrer: '' }, { search: '', origin: 'https://a.b' }, w, w, { open: async () => ({ keys: async () => [...bag.keys()].map(u => ({ url: `https://a.b${u}` })), delete: async (r: any) => bag.delete(new URL(r.url).pathname), match: async (u: string) => (bag.has(u) ? new Response(bag.get(u) as any) : undefined), put: async (u: string, r: Response) => void bag.set(u, new Uint8Array(await r.arrayBuffer())) }) }, async (u: string) => { asked.push(u); return server[u] ? new Response(server[u] as any) : new Response('', { status: 404 }); }, { log: () => {} });
  return { files: files as (n: string[]) => Promise<Uint8Array[]>, bag, asked };
};
test('5 and 13: the page of the avatar leaves the camera’s files on the phone, and uses no file but the right one', async () => {
  const b = (s: string) => new TextEncoder().encode(s), f = (url: string, d: Uint8Array) => ({ url, size: d.length, sha: createHash('sha256').update(d).digest('hex') }), face = b('face!'), hands = b('hands'), C = { files: { 'face.task': f('/p/face', face) }, keep: ['/p/face', '/p/hands'] };
  const a = await shared(C, { '/p/hands': hands, '/p/old': b('old') }, { '/p/face': face }); assert.deepEqual(await a.files(['face.task']), [face]); assert.deepEqual([...a.bag.keys()].sort(), ['/p/face', '/p/hands']); await a.files(['face.task']); assert.equal(a.asked.length, 1, 'the second time from the phone');
  const bad = await shared(C, { '/p/face': b('fake!') }, { '/p/face': face }); assert.deepEqual(await bad.files(['face.task']), [face]); assert.equal(bad.asked.length, 1, 'a wrong copy on the phone is read again');
  const worse = await shared(C, {}, { '/p/face': b('fake!') }); await assert.rejects(worse.files(['face.task']), /files/); assert.equal(worse.bag.size, 0);
});
test('15: every colour one can choose is one the server keeps as it is', () => { for (const c of [...SKINS, ...HAIR_COLOURS, ...LIPS, ...EYES, ...CLOTHS]) for (const i of [1, 3, 5]) assert.equal(parseInt(c.slice(i, i + 2), 16) % 8, 0, c); });
test('a photo of the whole body: the face is cut out, two people are noticed, the clothes give their colour', () => {
  const W = 900, H = 1600, face = (x: number, y: number, s: number) => [[x - s / 2, y - s * .6], [x + s / 2, y + s * .6]].map(([a, b]) => ({ x: a! / W, y: b! / H })), at = F.round1(face(450, 240, 100), W, H)!;
  assert.ok(at.s > 200 && at.s < 300 && at.x < 450 && at.x + at.s > 450 && at.y >= 0); assert.equal(F.round1(face(450, 700, 600), W, H), null); const edge = F.round1(face(20, 30, 90), W, H)!; assert.ok(edge.x === 0 && edge.y === 0);
  for (const [w, h] of [[900, 1600], [1600, 900], [1000, 1000]]) for (const o of F.windows(w, h)) assert.ok(o.x >= 0 && o.y >= 0 && o.x + o.s <= w! && o.y + o.s <= h! && o.s >= 400); assert.ok(F.windows(W, H).some((o: any) => o.x <= at.x && o.y <= at.y && o.x + o.s >= at.x + at.s && o.y + o.s >= at.y + at.s));
  assert.equal(F.several([at, { ...at, x: at.x + 10 }]), false); assert.equal(F.several([at, { ...at, x: at.x + 400 }]), true); assert.equal(F.several([at]), false);
  const I = { w: 90, h: 160, d: new Uint8ClampedArray(90 * 160 * 4) }, small = { x: 32, y: 10, s: 25 }; for (let i = 0; i < I.d.length; i += 4) I.d.set(i / 360 < 34 ? [200, 150, 110, 255] : [30, 90, 200, 255], i); assert.equal(F.clothOf(I, small, [200, 150, 110]), F.rough([30, 90, 200]));
  assert.equal(F.clothOf(I, small, [30, 95, 205]), null); assert.equal(F.clothOf(I, { x: 10, y: 80, s: 80 }, [200, 150, 110]), null);      // skin, or nothing below
});
