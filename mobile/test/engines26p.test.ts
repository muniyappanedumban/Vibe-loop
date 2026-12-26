/** The new engines, third set: turning photos, the mist map's picture, clean shapes on their way, light mode, words for a picture and the notes under it. */
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs';
import { axesOf, due, knob, LEAST, lighter, middle, plateBeat, roundSpeed, sizeFor, TOO_FAST } from '../src/engines/spinRules'; import { inOrder, turnOf } from '../src/engines/photoBytes'; import { onTheWay, tidy } from '../src/engines/shapes';
import { add, clear, earned, NO_MAP, readKept, viewOf } from '../src/engines/fog'; import { choiceOf, levelOf, pieceOf, widthOf } from '../src/engines/signalRules'; import { stateNear, STATE_POINT } from '../src/engines/skyRules'; import { designOf, pair, toneRow } from '../src/engines/palette';
import { factOf, midOf, photosOf, setSay, signsOf, wordsFor } from '../src/lib/pictureFacts'; import { pictureLabel } from '../src/lib/pictureLabel'; import { describeLine } from '../src/lib/describeLine';
const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8'), ENG = readdirSync(new URL('../src/engines', import.meta.url));

// ---------------------------------------------------------------- turn it round
/** The first bytes of a photo from a camera that only wrote down how it was held. */
const jpeg = (turn: number, small: boolean) => { const two = (n: number) => (small ? [n & 255, n >> 8] : [n >> 8, n & 255]), four = (n: number) => (small ? [...two(n & 65535), ...two(n >> 16)] : [...two(n >> 16), ...two(n & 65535)]), tiff = [...(small ? [0x49, 0x49] : [0x4d, 0x4d]), ...two(42), ...four(8), ...two(2), ...two(0x010f), ...two(2), ...four(1), ...four(0), ...two(0x0112), ...two(3), ...four(1), ...two(turn), 0, 0, ...four(0)], exif = [...'Exif'].map(c => c.charCodeAt(0)).concat(0, 0, ...tiff), len = exif.length + 2;
  return new Uint8Array([0xff, 0xd8, 0xff, 0xe0, 0, 6, 1, 1, 1, 1, 0xff, 0xe1, len >> 8, len & 255, ...exif, 0xff, 0xda, 0, 2]); };
test('a photo is turned the way the camera was held, whichever way the camera writes its numbers', () => {
  for (const small of [true, false]) assert.deepEqual([1, 3, 6, 8].map(n => turnOf(jpeg(n, small))), [0, 180, 90, 270]);
  assert.equal(turnOf(new Uint8Array(0)), 0); assert.equal(turnOf(new Uint8Array(40)), 0); assert.equal(turnOf(jpeg(6, true).slice(0, 30)), 0, 'a file that ends too early');
});
test('walking round: only the turn around the upright axis counts, on both kinds of phone, and photos come at even steps', () => {
  assert.deepEqual(axesOf({ alpha: 1, beta: 2, gamma: 3 }, 'android'), [1, 2, 3]); assert.deepEqual(axesOf({ alpha: 1, beta: 2, gamma: 3 }, 'ios'), [3, 2, 1]); assert.deepEqual(axesOf(null, 'ios'), [0, 0, 0]);
  assert.equal(Math.abs(roundSpeed([0, -9.81, 0], [0, 30, 0])), 30, 'the phone upright, turning round the product'); assert.ok(Math.abs(roundSpeed([0, -9.81, 0], [30, 0, 0])) < 1e-9, 'tipping it over is no turn'); assert.equal(Math.abs(roundSpeed([0, 0, -9.81], [0, 0, 20])), 20, 'the phone lying flat'); assert.equal(roundSpeed([0, 0, 0], [9, 9, 9]), 0);
  let have = 0; const at: number[] = []; for (let a = 0; a <= 400; a++) if (due(a, have, 12)) { at.push(a); have++; } assert.equal(have, 12); assert.equal(at[0], 0); assert.ok(at.slice(1).every((x, i) => Math.abs(x - at[i] - 30) <= 2)); assert.ok(due(-40, 1, 12), 'the other way round too'); assert.ok(TOO_FAST > 20);
});
test('a plate that turns: turn, hold still, photo; a weak network loads half the photos but never too few', () => {
  assert.equal(plateBeat(0, 2).part, 'turn'); assert.equal(plateBeat(1500, 2).part, 'still'); assert.equal(plateBeat(2000, 2).part, 'photo'); const l = Array.from({ length: 24 }, (_, i) => `p${i}`); assert.equal(lighter(l, false).length, 24); assert.deepEqual(lighter(l, true).slice(0, 3), ['p0', 'p2', 'p4']); assert.equal(lighter(l.slice(0, 12), true).length, 12, `never under ${LEAST}`);
});
test('all photos get the shape of the first one, from the middle, and the camera takes the smallest size that is good enough', () => {
  assert.deepEqual(middle(400, 300, 4 / 3), { x: 0, y: 0, w: 400, h: 300 }); assert.deepEqual(middle(400, 300, 1), { x: 50, y: 0, w: 300, h: 300 }); const t = middle(300, 400, 1); assert.deepEqual([t.w, t.h, t.x, t.y], [300, 300, 0, 50]);
  const s = sizeFor(['640x480', '1920x1080', '1600x1200', '4000x3000', 'High'], 1000)!; assert.ok(['1600x1200', '1920x1080'].includes(s), s); assert.equal(sizeFor([], 1000), undefined);
  const [x0, y0] = knob(0, 8, 100, 40), [x2, y2] = knob(2, 8, 100, 40); assert.deepEqual([Math.round(x0), Math.round(y0)], [0, 40], 'it starts in front'); assert.deepEqual([Math.round(x2), Math.round(y2)], [100, 0]);
});
test('the colours of a photo come in one order, however the phone keeps them', () => {
  const want = [10, 20, 30, 255]; for (const [k, d] of [['RGBA', [10, 20, 30, 255]], ['BGRA', [30, 20, 10, 255]], ['ARGB', [255, 10, 20, 30]], ['ABGR', [255, 30, 20, 10]], ['RGB', [10, 20, 30]], ['BGR', [30, 20, 10]]] as [string, number[]][]) assert.deepEqual([...inOrder(new Uint8Array(d), 1, 1, k)!], want, k);
  assert.equal(inOrder(new Uint8Array(4), 1, 1, 'YUV'), null); assert.equal(inOrder(new Uint8Array(3), 1, 1, 'RGBA'), null, 'too short');
});

// ---------------------------------------------------------------- the mist
test('mist: a picture for others never shows a square finer than about 17 km, and a badge is given once', () => {
  let seen = {}; for (let i = 0; i < 30; i++) seen = add(seen, { lat: 12.13 + i * 0.02, lon: 78.16, ms: i * 6e5 }, null).seen; const v = viewOf({ lat: 12.4, lng: 78.16 }, 9, 390, 600); assert.ok(v.n > 12.4 && v.s < 12.4 && v.w < 78.16 && v.e > 78.16);
  const near = clear(seen, v, 390, 600), wide = clear(seen, v, 390, 600, 5, 8); assert.ok(near.length && wide.length); assert.ok(Math.min(...wide.map(b => b.w)) >= 7.5 * Math.min(...near.map(b => b.w)), 'eight squares wide at least');
  const k = { ...NO_MAP, on: true, seen }; const a = earned(k, 100); assert.ok(a.fresh.includes('first') && a.fresh.includes('near')); assert.deepEqual(earned(a.kept, 101).fresh, []); assert.deepEqual(readKept({ on: 'yes', seen: { '../x': 4, 'a1:b2': 3 }, places: null }), { ...NO_MAP, seen: { 'a1:b2': 3 } });
});

// ---------------------------------------------------------------- clean shapes on their way
test('a drawn ring goes to the clean one without twisting, and starts exactly as it was drawn', () => {
  const raw = Array.from({ length: 60 }, (_, i) => { const t = i / 59 * 6.2; return [0.5 + 0.3 * Math.cos(t) + 0.01 * Math.sin(9 * t), 0.5 + 0.3 * Math.sin(t)] as [number, number]; }), done = tidy(raw, 1); assert.equal(done.kind, 'circle'); const go = onTheWay(raw, done.pts, 1);
  assert.ok(Math.hypot(go(0)[0][0] - raw[0][0], go(0)[0][1] - raw[0][1]) < 0.02); const a = go(0), b = go(1); assert.ok(a.every((p, i) => Math.hypot(p[0] - b[i][0], p[1] - b[i][1]) < 0.09), 'each point moves only a little: nothing turns round'); assert.equal(a.length, b.length);
});

// ---------------------------------------------------------------- light mode
test('light mode: 2G always, 3G when the admin says so or it is slow, no network is no weak one; small pieces and small pictures only then', () => {
  const cell = (gen: any) => ({ on: true, kind: 'cellular', gen }) as any; assert.equal(levelOf(cell('2g'), false, 'slow'), 'weak'); assert.equal(levelOf(cell('3g'), false, '3g'), 'weak'); assert.notEqual(levelOf(cell('3g'), false, '2g'), 'weak'); assert.equal(levelOf(cell('3g'), true, '2g'), 'weak'); assert.equal(levelOf({ on: false } as any, true, '3g'), 'none');
  assert.equal(choiceOf('x'), 'auto'); assert.equal(pieceOf(true, 8e6), 256 * 1024); assert.equal(pieceOf(false, 8e6), 8e6); assert.equal(pieceOf(true, 1000), 1000); assert.equal(widthOf(true, 800, 240), 240); assert.equal(widthOf(true, 800, 240, true), 800, 'a tap asks for the full one'); assert.equal(widthOf(false, 800, 240), 800);
});

// ---------------------------------------------------------------- the sky of a place, colours of a photo
test('the state nearest to a place, and none outside India', () => { for (const [st, a, b] of [['TN', 13.0, 80.2], ['TN', 12.13, 78.16], ['TN', 12.6, 77.95], ['KA', 13.1, 77.5], ['KA', 13.0, 76.1], ['DL', 28.6, 77.2], ['AP', 13.5, 79.5], ['TG', 17.5, 78.4], ['KL', 10.5, 76.2], ['MH', 19.2, 73.0], ['PY', 11.92, 79.81], ['WB', 27.0, 88.26], ['AS', 26.2, 91.7]] as [string, number, number][]) assert.equal(stateNear(a, b), st, `${a}, ${b}`); assert.equal(stateNear(51.5, -0.1), null); assert.ok(Object.keys(STATE_POINT).length >= 28); });
test('photo colours: the tapped colour leads, lines to draw with differ, and an own page gets a design whose words can be read', () => {
  const list = [{ hex: '#C04A1E', share: 0.5 }, { hex: '#1E6FC0', share: 0.3 }, { hex: '#BC4C22', share: 0.1 }, { hex: '#808080', share: 0.1 }]; assert.notEqual(Math.round(pair(list).a), Math.round(pair(list, 1).a)); const row = toneRow(list); assert.ok(row.length >= 2 && row.length < 4, 'two that look the same are one'); assert.equal(designOf('ocean'), null);
  const d = designOf('photo:#8A3B12-#0F5B78')!; const lum = (h: string) => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(c => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)).reduce((a, c, i) => a + c * [0.2126, 0.7152, 0.0722][i], 0), ratio = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  assert.ok(ratio(d.ink, d.bg) >= 4.5 && ratio(d.onAccent, d.accent) >= 4.45, JSON.stringify(d));
});

// ---------------------------------------------------------------- words for a picture, and the note under it
const SEEN = { shape: 'wide', light: 'bright', colours: ['blue', 'white'], text: 'Open 9 to 6', wordsRead: true } as const, plain = (_: string, t: string) => t;
test('a picture without a description says what is on it; words of the author count more; a video says nothing of that', () => {
  setSay(null as any); const p: any = { by: 'u2', kind: 'photo', media: [{ kind: 'image', url: '/media/md_1.jpg?w=2', alt: '' }, { kind: 'image', url: '/media/md_2.jpg', alt: 'My terrace' }, { kind: 'video', url: '/media/md_3.mp4' }], pictures: { md_1: { seen: SEEN }, md_2: { edited: ['tool'] } } };
  assert.equal(midOf('https://a.b/media/md_9.webp?sig=1'), 'md_9'); assert.deepEqual(photosOf(p).map(x => [x.id, x.alt]), [['md_1', ''], ['md_2', 'My terrace']]); assert.deepEqual(signsOf(p), ['tool']); assert.equal(wordsFor(factOf(p, '/media/md_1.jpg')), '', 'nothing while the part is off');
  setSay((s: any) => describeLine(s, null, plain, 200)); const said = pictureLabel(p, 'Meena'); assert.match(said, /^3 photos and videos by Meena\. 1: A wide picture\. It is bright\. Colours: blue, white\. Words in it: “Open 9 to 6”\. 2: My terrace$/); setSay(null as any); assert.equal(pictureLabel(p, 'Meena'), '3 photos and videos by Meena. 2: My terrace');
});
test('a page full of writing is named, and the line is never longer than a description may be', () => { const s = { ...SEEN, page: true, text: 'word '.repeat(80).trim() } as any; const line = describeLine(s, null, plain, 200); assert.match(line, /a page with writing/); assert.ok(line.length <= 200); });

// ---------------------------------------------------------------- how they sit in the app
test('every new page opens only with its own switch, and what stands on other pages asks for its switch too', () => {
  const app = src('App.tsx'), gate = src('src/lib/meGate.ts'); for (const [page, key] of [['CalmSounds', 'calmSounds'], ['MathSteps', 'mathSteps'], ['SwaraTutor', 'swaraTutor'], ['SoundAlert', 'soundAlert'], ['StudyDecks', 'deckShare'], ['StarMap', 'starMap'], ['MakeSpace', 'spaceSaver'], ['PhotoColours', 'photoColours'], ['SpinMake', 'spinView'], ['MistMap', 'exploreFog'], ['EditedSigns', 'editedSigns'], ['PictureWords', 'pictureWords']]) { assert.ok(app.includes(`${page}: needs('${key}', ${page})`), page); assert.ok(gate.includes(`['${page}', '${key}']`), page); }
  const social = src('src/screens/Social.tsx'); assert.match(social, /<WordsUnder post=\{p\} \/><SignNote post=\{p\} \/>/); assert.match(app, /<LightSignalHost \/><PictureWordsHost \/>/); assert.match(src('src/screens/shop/Product.tsx'), /<TurnRound/); assert.match(src('src/screens/CityMap.tsx'), /<MistLayer/); assert.match(src('src/components/DrawPad.tsx'), /useSnap/); assert.match(src('src/chat/Board.tsx'), /useSnap/);
  for (const [f, key] of [['Spin.tsx', 'spinView'], ['Mist.tsx', 'exploreFog'], ['Snap.tsx', 'doodleSnap'], ['Doodle.tsx', 'doodleSnap'], ['PictureWords.tsx', 'pictureWords'], ['EditedSigns.tsx', 'editedSigns'], ['Sky.tsx', 'liveSky']]) assert.match(src(`src/engines/${f}`), new RegExp(`use(Switch|Feature)\\('${key}'\\)`), f);
});
test('photos, voice and the path of a person stay on the phone: no engine that promises it talks to a server', () => {
  for (const f of ['Mist.tsx', 'Space.tsx', 'SoundAlert.tsx', 'Swara.tsx', 'Stars.tsx', 'Colours.tsx', 'fog.ts', 'hear.ts', 'useEar.ts', 'alerts.ts', 'photoReader.ts', 'palette.ts', 'spaceRules.ts']) if (ENG.includes(f)) for (const m of src(`src/engines/${f}`).matchAll(/\b(?:api|call|fetch|uploadMedia|uploadResumable)\w*\(([^)]{0,80})/g)) assert.match(m[1], /photo-colours/, `${f}: ${m[0]}`);
});
