// My own avatar (features.myAvatar, OFF): the sums behind it, without a screen, so they can be tested (mobile/test/myAvatar.test.ts). The page face.mjs carries this file inside itself (eye_page.py puts them together).
// From the 478 points the vision file finds on a face it takes 18 proportions, compares each with a neutral head and rounds it to whole steps from -8 to 8. Only these steps are kept: the points themselves never leave this page.
// The neutral head (head.json) is Google's canonical face model, 468 points, Apache-2.0: github.com/google-ai-edge/mediapipe, face_geometry/data/canonical_face_model.obj, commit a908d668. It is nobody's face.
const { abs, min, max, hypot, sqrt, sin, cos, atan2, exp, round, PI } = Math, cl = (v, a = 0, b = 1) => v < a ? a : v > b ? b : v, lerp = (a, b, t) => a + (b - a) * t, st = (a, b, v) => { v = cl((v - a) / (b - a)); return v * v * (3 - 2 * v); };
export const RING = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109];
export const EYE_R = { up: [246, 161, 160, 159, 158, 157, 173], low: [7, 163, 144, 145, 153, 154, 155], a: 33, b: 133 }, EYE_L = { up: [466, 388, 387, 386, 385, 384, 398], low: [249, 390, 373, 374, 380, 381, 382], a: 263, b: 362 };
export const LIPS_IN = { up: [191, 80, 81, 82, 13, 312, 311, 310, 415], low: [95, 88, 178, 87, 14, 317, 402, 318, 324], a: 78, b: 308 }, LIPS_OUT = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 375, 321, 405, 314, 17, 84, 181, 91, 146];
export const BROWS = [[70, 63, 105, 66, 107, 55, 65, 52, 53, 46], [300, 293, 334, 296, 336, 285, 295, 282, 283, 276]];
const loop = o => [o.a, ...o.up, o.b, ...[...o.low].reverse()], STILL = [33, 133, 362, 263, 168, 6, 197, 1, 2, 234, 454, 127, 356, 10, 151, 172, 397, 152, 205, 425];

/** The neutral head: points in centimetres, x to the left of the person, y up, z towards the camera. Without the skin over the eyes and between the lips. */
export function template(d) {
  const p = Float64Array.from(d.v, x => x / 100), shut = [loop(EYE_R), loop(EYE_L), loop(LIPS_IN)].map(l => new Set(l)), f = [];
  for (let i = 0; i < d.f.length; i += 3) { const t = [d.f[i], d.f[i + 1], d.f[i + 2]]; if (!shut.some(s => t.every(k => s.has(k)))) f.push(...t); }
  const twin = new Int32Array(468); for (let i = 0; i < 468; i++) { let b = 1e9; for (let j = 0; j < 468; j++) { const q = hypot(p[i * 3] + p[j * 3], p[i * 3 + 1] - p[j * 3 + 1], p[i * 3 + 2] - p[j * 3 + 2]); if (q < b) { b = q; twin[i] = j; } } }
  return { p, f, twin, m: null };
}

// ---------- the proportions ----------
const at = (p, i, k) => p[i * 3 + k], far = (p, a, b) => hypot(at(p, a, 0) - at(p, b, 0), at(p, a, 1) - at(p, b, 1), at(p, a, 2) - at(p, b, 2)), Y = (p, a, b) => at(p, a, 1) - at(p, b, 1), mid = (p, l, k) => l.reduce((s, i) => s + at(p, i, k), 0) / l.length;
/** name, how it is measured, how much one step is: a part of the neutral head's own (true) or centimetres (false), and whether a photo from the side knows it better. */
export const PROPS = [
  ['wide', p => far(p, 234, 454), .02, true], ['jaw', p => far(p, 172, 397), .025, true], ['chin', p => far(p, 149, 378), .03, true], ['top', p => far(p, 54, 284), .02, true],
  ['high', p => Y(p, 10, 168), .035, true], ['low', p => Y(p, 2, 152), .025, true], ['eyeW', p => (far(p, 33, 133) + far(p, 362, 263)) / 2, .025, true], ['eyeH', p => (far(p, 159, 145) + far(p, 386, 374)) / 2, .08, true],
  ['eyeGap', p => far(p, 133, 362), .03, true], ['eyeTilt', p => (Y(p, 33, 133) + Y(p, 263, 362)) / 2, .06, false], ['browUp', p => (Y(p, 105, 159) + Y(p, 334, 386)) / 2, .09, false], ['browTilt', p => (Y(p, 107, 70) + Y(p, 336, 300)) / 2, .09, false],
  ['noseW', p => far(p, 129, 358), .03, true], ['noseL', p => Y(p, 168, 2), .025, true], ['noseOut', p => at(p, 1, 2) - mid(p, [205, 425], 2), .14, false, true], ['lipW', p => far(p, 61, 291), .03, true],
  ['lipFull', p => Y(p, 0, 13) + Y(p, 14, 17), .07, true], ['chinOut', p => at(p, 152, 2) - mid(p, [172, 397], 2), .22, false, true]];
export const NAMES = PROPS.map(q => q[0]), MOST = 8;
const measure = p => PROPS.map(q => q[1](p));
/** How far a face is from the neutral head, in steps, not rounded yet. */
export function steps(T, p) { T.m ??= measure(T.p); return measure(p).map((v, i) => (PROPS[i][3] ? v / T.m[i] - 1 : v - T.m[i]) / PROPS[i][2]); }
/** What is kept: whole steps, so coarse that many people share them. */
export const coarse = l => Object.fromEntries(NAMES.map((n, i) => [n, cl(round(Number.isFinite(l[i]) ? l[i] : 0), -MOST, MOST) + 0]));

// ---------- laying a face on the neutral head ----------
/** The points of one photo (0 to 1, y down) turned, moved and sized onto the neutral head: {p, yaw, pitch, roll} in degrees. */
export function lay(T, pts, w, h) {
  const q = pts.map(a => [a.x * w, -a.y * h, -(a.z ?? 0) * w]), n = STILL.length, a = [0, 0, 0], b = [0, 0, 0]; for (const i of STILL) for (let k = 0; k < 3; k++) { a[k] += q[i][k] / n; b[k] += at(T.p, i, k) / n; }
  const S = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]; let va = 0, vb = 0; for (const i of STILL) { const u = q[i].map((x, k) => x - a[k]), v = [0, 1, 2].map(k => at(T.p, i, k) - b[k]); for (let r = 0; r < 3; r++) { va += u[r] ** 2; vb += v[r] ** 2; for (let c = 0; c < 3; c++) S[r][c] += u[r] * v[c]; } }
  if (!(va > 0)) return null;
  // Horn's way: the turn is the strongest direction of a 4 x 4 table
  const [[xx, xy, xz], [yx, yy, yz], [zx, zy, zz]] = S, N = [[xx + yy + zz, yz - zy, zx - xz, xy - yx], [yz - zy, xx - yy - zz, xy + yx, zx + xz], [zx - xz, xy + yx, yy - xx - zz, yz + zy], [xy - yx, zx + xz, yz + zy, zz - xx - yy]], add = sqrt(va * vb) * 2;
  let e = [1, .02, .03, .01]; for (let t = 0; t < 400; t++) { const g = N.map((r, i) => r.reduce((s, x, j) => s + x * e[j], 0) + add * e[i]), l = hypot(...g); e = g.map(x => x / l); }
  const [o, x, y, z] = e, R = [[o * o + x * x - y * y - z * z, 2 * (x * y - o * z), 2 * (x * z + o * y)], [2 * (x * y + o * z), o * o - x * x + y * y - z * z, 2 * (y * z - o * x)], [2 * (x * z - o * y), 2 * (y * z + o * x), o * o - x * x - y * y + z * z]], s = sqrt(vb / va), p = new Float64Array(468 * 3);
  for (let i = 0; i < 468; i++) for (let r = 0; r < 3; r++) p[i * 3 + r] = s * (R[r][0] * (q[i][0] - a[0]) + R[r][1] * (q[i][1] - a[1]) + R[r][2] * (q[i][2] - a[2])) + b[r];
  const d = 180 / PI; return { p, yaw: atan2(-R[2][0], hypot(R[2][1], R[2][2])) * d, pitch: atan2(R[2][1], R[2][2]) * d, roll: atan2(R[1][0], R[0][0]) * d };
}
/** How different the two halves are, as a part of the width: 0 is a mirror. */
export function uneven(T, p) { let s = 0; for (let i = 0; i < 468; i++) { const j = T.twin[i]; s += hypot(at(p, i, 0) + at(p, j, 0), at(p, i, 1) - at(p, j, 1)); } return s / 468 / far(T.p, 234, 454); }

// ---------- what a photo is like ----------
/** Refuses a photo with a plain reason, or says nothing. m: {faces, wide: the face as a part of the picture, px: its width in points, white: how bright the brightest calm parts are, eyeWhite, yaw, pitch}. Never judged by how dark a skin is: only by the light around it and in the eyes. */
export function refuse(m) { return !m.faces ? 'none' : m.faces > 1 ? 'many' : m.px < 90 || m.wide < .1 ? 'small' : m.white < .3 && m.eyeWhite < .24 ? 'dark' : abs(m.yaw) > 50 || abs(m.pitch) > 32 ? 'turned' : ''; }
// ---------- a photo of the whole body: the face is cut out first and looked at again ----------
const inside = (x, y, s, w, h) => { s = min(s, w, h); return { x: round(cl(x, 0, w - s)), y: round(cl(y, 0, h - s)), s: round(s) }; };
/** Where to look when no face was found in the whole photo: squares over its upper part, where a head is. */
export function windows(w, h) { const s = min(w, h) * .55, out = []; for (const y of w > h ? [0, .5] : [0, .22]) for (const x of [.5, 0, 1]) out.push(inside(x * (w - s), y * (h - s), s, w, h)); return out; }
/** The square round a face, pts 0 to 1 of a picture of w x h: room for the hair and the neck. null when the face already fills the picture. */
export function round1(pts, w, h) { let a = 9, b = -9, c = 9, d = -9; for (const p of pts) { a = min(a, p.x); b = max(b, p.x); c = min(c, p.y); d = max(d, p.y); } const s = max((b - a) * w, (d - c) * h) * 2.1; return s > min(w, h) * .82 ? null : inside((a + b) / 2 * w - s / 2, (c + d) / 2 * h - s * .54, s, w, h); }
/** Two faces that are one and the same: their middles lie close together. l: [{x, y, s}] in points of the photo. */
export const several = l => l.some((a, i) => l.some((b, j) => j > i && hypot(a.x + a.s / 2 - b.x - b.s / 2, a.y + a.s / 2 - b.y - b.s / 2) > (a.s + b.s) * .2));
/** The colour of the clothes below a face (at: the square of round1), or null: nothing below, or it is skin. */
export function clothOf(I, at, skin) { const x = at.x + at.s / 2, y = at.y + at.s, l = []; for (const v of [.12, .3, .5]) for (const u of [-.3, -.15, .15, .3]) { const p = [x + u * at.s, y + v * at.s]; if (p[0] >= 0 && p[1] >= 0 && p[0] < I.w && p[1] < I.h) l.push(pick(I, [p], max(1, round(at.s / 40)))); } const c = l.filter(Boolean); if (c.length < 6) return null; const m = [0, 1, 2].map(k => middle(c.map(q => q[k]))); return apartC(m, skin) < .12 ? null : rough(m); }
const word = v => v >= .72 ? 'good' : v >= .42 ? 'fair' : 'weak';
/** light, angle, number of photos and all of it together, in words only. l: [{white, eyeWhite, side, px, yaw, pitch, p}] */
export function quality(l) {
  if (!l.length) return null; const front = l.reduce((a, b) => abs(b.yaw) + abs(b.pitch) < abs(a.yaw) + abs(a.pitch) ? b : a), light = cl(max(st(.3, .7, front.white), st(.24, .55, front.eyeWhite)) - st(.18, .5, front.side) * .5), angle = cl(1 - st(8, 34, abs(front.yaw)) * .7 - st(12, 32, abs(front.pitch)) * .5) * (.55 + .45 * st(90, 230, front.px));
  const sides = l.some(m => m.yaw > 14) + l.some(m => m.yaw < -14), many = l.length === 1 ? .35 : cl(.45 + .12 * (l.length - 1) + .14 * sides);
  let apart = 0; if (l.length > 1) { const a = PROPS.map((_, i) => l.reduce((s, m) => s + m.s[i], 0) / l.length); for (const m of l) apart = max(apart, m.s.reduce((s, v, i) => s + (i === 7 || i === 15 || i === 16 ? 0 : min(12, abs(v - a[i]))), 0) / (PROPS.length - 3)); }
  const mixed = apart > 1.5, all = min(light, angle) * .7 + many * .3 - (mixed ? .3 : 0); return { light: word(light), angle: word(angle), photos: l.length, word: word(min(all, min(light, angle) + .25, l.length > 1 ? 1 : .7)), ...(mixed ? { mixed: true } : {}) };
}
/** Several photos become one set of steps: the one from the front knows widths and heights best, one from the side knows how far nose and chin stand out. */
export function together(T, l) {
  for (const m of l) m.s = steps(T, m.p); const w = l.map(m => cos(min(80, abs(m.yaw)) * PI / 180) ** 6 * cos(min(80, abs(m.pitch)) * PI / 180) ** 3 + .02), d = l.map(m => .25 + abs(sin(m.yaw * PI / 180)) * 1.5);
  return PROPS.map((q, i) => { const g = q[4] ? d : w; return l.reduce((s, m, j) => s + m.s[i] * g[j], 0) / g.reduce((a, b) => a + b, 0); });
}

// ---------- colours, from a small copy of the photo ----------
export const hex = c => '#' + c.map(v => cl(round(v), 0, 255).toString(16).padStart(2, '0')).join(''), rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), lum = c => (.299 * c[0] + .587 * c[1] + .114 * c[2]) / 255;
/** Sixteen shades of each light are enough: a colour that says less about the photo. */
export const rough = c => hex(c.map(v => min(255, round(v / 17) * 17)));
const middle = l => { const s = [...l].sort((a, b) => a - b); return s.length ? s[s.length >> 1] : 0; }, apartC = (a, b) => hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) / 255;
/** The middle colour of small squares round these places. */
export function pick(I, places, r = 2) { const c = [[], [], []]; for (const [X, Y0] of places) for (let y = round(Y0) - r; y <= round(Y0) + r; y++) for (let x = round(X) - r; x <= round(X) + r; x++) if (x >= 0 && y >= 0 && x < I.w && y < I.h) { const i = (y * I.w + x) * 4; for (let k = 0; k < 3; k++) c[k].push(I.d[i + k]); } return c[0].length ? c.map(middle) : null; }
const EYES = ['#3b2314', '#6b4423', '#8a6a34', '#5f7a4a', '#5a82a8', '#7d8790'];
/** Light, skin, hair, beard, glasses, lips and eyes of one photo: guesses, every one can be changed by hand. pts: 0 to 1. */
export function colours(I, pts) {
  const P = i => [pts[i].x * I.w, pts[i].y * I.h], mixP = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t)], W = hypot(P(234)[0] - P(454)[0], P(234)[1] - P(454)[1]), r = max(1, round(W / 60)), up = mixP(P(152), P(10), 1), H = [P(10)[0] - P(152)[0], P(10)[1] - P(152)[1]], hl = hypot(...H) || 1, u = [H[0] / hl, H[1] / hl], side = [-u[1], u[0]];
  const along = (a, n, s = 0) => [a[0] + u[0] * n * hl + side[0] * s * W, a[1] + u[1] * n * hl + side[1] * s * W], one = l => pick(I, l, r) ?? [128, 128, 128];
  // the light: the whites of the eyes, and the brightest calm parts of the picture
  const hist = new Uint32Array(256); for (let i = 0; i < I.d.length; i += 16) hist[round(lum([I.d[i], I.d[i + 1], I.d[i + 2]]) * 255)]++; let n = 0, white = 0; const all = hist.reduce((a, b) => a + b, 0); for (let v = 255; v >= 0; v--) { n += hist[v]; if (n > all * .04) { white = v / 255; break; } }
  const eyeSpots = pts.length > 473 ? [[468, 33], [468, 133], [473, 362], [473, 263]].map(([i, c]) => mixP(P(i), P(c), .62)) : [], whites = eyeSpots.map(s => pick(I, [s], max(0, r - 1))).filter(Boolean).sort((a, b) => lum(b) - lum(a)).slice(0, 2), ew = whites.length ? [0, 1, 2].map(k => whites.reduce((s, c) => s + c[k], 0) / whites.length) : null, eyeWhite = ew ? lum(ew) : 0;
  const calm = ew && eyeWhite > .3 && max(...ew) - min(...ew) < 90, tone = calm ? ew.map(c => cl((ew[0] + ew[1] + ew[2]) / 3 / max(c, 1), .86, 1.16)) : [1, 1, 1], lift = cl(.74 / max(calm ? eyeWhite : white * .85, .2), .85, 1.4), fair = c => c.map((v, k) => cl(v * tone[k] * lift, 0, 255));
  const left = one([50, 205, 101].map(P)), right = one([280, 425, 330].map(P)), raw = one([50, 205, 101, 280, 425, 330, 151, 9, 108, 337].map(P)), L = max(lum(raw), .02), sideDark = abs(lum(left) - lum(right)) / max(lum(left), lum(right), .02);
  // hair: above the forehead, beside the jaw and under it
  const over = [.1, .16, .22].flatMap(n0 => [-.12, 0, .12].map(s => along(up, n0, s))).filter(([x, y]) => x >= 0 && y >= 0 && x < I.w && y < I.h).map(p => pick(I, [p], r)).filter(Boolean), hairRaw = over.length ? [0, 1, 2].map(k => middle(over.map(c => c[k]))) : null, hasHair = !!hairRaw && apartC(hairRaw, raw) > .16 && lum(hairRaw) < L * .95;
  const like = p => { const c = p[0] >= 0 && p[1] >= 0 && p[0] < I.w && p[1] < I.h ? pick(I, [p], r) : null; return !!c && hasHair && apartC(c, hairRaw) < .13 && apartC(c, raw) > .12; }, both = (down, out) => like(along(P(172), down, -out)) && like(along(P(397), down, out)), jaw = both(0, .14) || both(0, .2), hair = !hairRaw ? 'Short' : !hasHair ? 'None' : jaw ? both(-.28, .2) || both(-.28, .28) ? 'Long' : 'Bob' : 'Short';
  // a cap, a scarf or a wall has a colour no hair has: then the brows say it. A scarf or a turban is never set here, only by the person
  const brow = one([105, 66, 334, 296].map(P)), ownHair = c => { const m = max(...c), s = m - min(...c); return m < 70 || c[0] >= c[1] - 6 && c[1] >= c[2] - 8 && s / m < .75; }, hairC = hasHair && ownHair(hairRaw) ? hairRaw : lum(brow) < L * .8 ? brow : null;
  // a beard is darker than the cheeks at the chin and the jaw, a moustache only over the lip
  const chin = lum(one([199, 208, 428, 171, 396].map(P))) / L, side2 = lum(one([172, 136, 397, 365].map(P))) / L, lip = lum(one([164, 167, 393].map(P))) / L, beard = chin < .66 && side2 < .78 ? 'Beard' : chin < .82 && side2 < .88 && lip < .86 ? 'Stubble' : lip < .6 ? 'Moustache' : 'None';
  // glasses: a sharp dark or bright line across the bridge of the nose and under both eyes
  const jump = (a, b) => { let j = 0, was = null; for (let i = 0; i <= 28; i++) { const c = pick(I, [mixP(a, b, i / 28)], 0); if (!c) continue; if (was !== null) j = max(j, abs(lum(c) - was)); was = lum(c); } return j / L; }, glasses = jump(P(8), P(197)) > .3 && jump(P(230), P(50)) > .24 && jump(P(450), P(280)) > .24 ? 'Round' : 'None';
  const natural = c => { const v = max(c[0], c[1], 1), q = [v, cl(c[1], v * .62, v * .87), cl(c[2], v * .44, v * .82)], k = max(lum(c), .05) / lum(q); return q.map(x => min(250, x * k)); }, lipsC = fair(one([17, 0, 84, 314].map(P))), own = natural(fair(raw)), iris = pts.length > 473 ? fair(one([mixP(P(468), P(471), .6), mixP(P(468), P(469), .6), mixP(P(473), P(476), .6), mixP(P(473), P(474), .6)])) : [60, 40, 30], eyes = EYES.reduce((a, b) => apartC(rgb(b), iris) < apartC(rgb(a), iris) ? b : a);
  return { white, eyeWhite, side: sideDark, skin: rough(own), hair, hairColour: hairC ? rough(fair(hairC)) : '#221100', beard, glasses, lips: rough([0, 1, 2].map(k => lerp(own[k] * [.86, .55, .55][k], lipsC[k], .6))), eyes: max(...iris) - min(...iris) < 14 && lum(iris) < .4 ? EYES[0] : eyes };
}

// ---------- the head in three dimensions ----------
/** The neutral head pulled into the kept proportions. It pulls, measures and corrects itself until each proportion is right. */
export function shaped(T, shape) {
  T.m ??= measure(T.p); const want = PROPS.map((q, i) => { const s = cl(Number(shape?.[q[0]]) || 0, -MOST, MOST) * q[2]; return q[3] ? T.m[i] * (1 + s) : T.m[i] + s; }), k = PROPS.map((q, i) => q[3] ? 1 : 0), Q = Object.fromEntries(NAMES.map((n, i) => [n, i])); let p = T.p;
  for (let turn = 0; turn < 14; turn++) {
    p = pull(T.p, k, Q); const m = measure(p); if (turn === 13) break; for (let i = 0; i < k.length; i++) k[i] = PROPS[i][3] ? cl(k[i] * (1 + (want[i] / max(m[i], .01) - 1) * .8), .2, 2.4) : cl(k[i] + (want[i] - m[i]) * .7, -4, 4);
  } return p;
}
function pull(t, k, Q) {
  const o = new Float64Array(t.length), g = n => k[Q[n]], near = (x, y, cx, cy, rx, ry) => exp(-(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2));
  for (let i = 0; i < t.length; i += 3) {
    const X = t[i], y0 = t[i + 1], s = X < 0 ? -1 : 1, a = abs(X); let x = a, y = y0, z = t[i + 2];
    // features first, each round its own middle
    const e = near(a, y0, 3.18, 2.62, 1.9, 1.05), ew = near(a, y0, 3.18, 2.62, 1.9, 1.5), n = near(a, y0, 0, -1, 2.3, 1.7), l = near(a, y0, 0, -4.4, 3, 1.5), b = near(a, y0, 3.9, 4.8, 2.6, .9), out = near(a, y0, 0, -1.1, 1.7, 2.6), c = near(a, y0, 0, -8.6, 3.4, 2.6);
    x += (a - 3.18) * (g('eyeW') - 1) * ew + 1.86 * (g('eyeGap') - 1) * ew; y += (y0 - 2.62) * (g('eyeH') - 1) * e + (a - 1.86) / 2.6 * g('eyeTilt') * e;
    x += a * (g('noseW') - 1) * n + a * (g('lipW') - 1) * l; const dl = y0 + 4.26; y += (abs(dl) > .02 ? dl : 0) * (g('lipFull') - 1) * l; y += g('browUp') * b + (2.7 - a) / 4.3 * g('browTilt') * b; z += g('noseOut') * out + g('chinOut') * c;
    // then the outline: how wide at each height, how long above the eyes, at the nose and below it
    const wide = lerp(1, y0 > 1 ? lerp(g('wide'), g('top'), st(2.5, 6.6, y0)) : y0 > -6.2 ? lerp(g('jaw'), g('wide'), st(-6.2, .4, y0)) : lerp(g('chin'), g('jaw'), st(-8.5, -6.2, y0)), st(1.4, 5, a) * (y0 < -6 ? 1 : .85) + (y0 < -7.5 ? .15 : 0));
    x *= wide; const top = 3.27, nose = -2.09; y = y0 > top ? y + (y0 - top) * (g('high') - 1) : y0 > nose ? y : y - (nose - y0) * (g('low') - 1); if (y0 <= top) y -= (top - max(y0, nose)) * (g('noseL') - 1) * st(top, nose, y0);
    o[i] = s * x; o[i + 1] = y; o[i + 2] = z;
  } return o;
}
/** The back of the head: six rings from the edge of the face to one point behind. Returns [points, triangles]; the first 36 points of a ring lie on RING. */
export function whole(T, face) {
  const p = [...face], f = [...T.f], N = RING.length, K = 7, cx = 0, half = far(face, 234, 454) / 2, topY = face[10 * 3 + 1], cy = 1.6; let was = RING;
  for (let k = 1; k <= K; k++) { const a = k / K * PI / 2, ring = []; for (let j = 0; j < N; j++) { if (k === K) { if (!j) { ring.push(p.length / 3); p.push(cx, cy + 1, -12.6); } else ring.push(ring[0]); continue; }
    const i = RING[j], x = face[i * 3], y = face[i * 3 + 1], z = face[i * 3 + 2], low = st(1, -7, y), deep = -12.6 + low * 4.2 - z, bulge = 1 + sin(a * 2) * .15 * st(-5, 3, y), c = cos(a), lift = sin(a * 2) * 3.3 * st(2.5, topY, y); ring.push(p.length / 3); const c2 = y > cy ? c : 1 - (1 - c) ** 1.7; p.push(x * lerp(1, c2, .96) * bulge, lerp(cy + 1, y, c2) + lift, z + sin(a) * deep); }
    for (let j = 0; j < N; j++) { const j2 = (j + 1) % N, A = was[j], B = was[j2], C = ring[j], D = ring[j2]; f.push(A, C, B); if (C !== D) f.push(B, C, D); } was = ring; }
  return { p: Float64Array.from(p), f: outward(p, f, T.f.length), half };
}
/** Every triangle looks away from the middle of the head. */
function outward(p, f, from) { let s = 0; for (let i = from; i < f.length; i += 3) { const [a, b, c] = [f[i], f[i + 1], f[i + 2]].map(k => [p[k * 3], p[k * 3 + 1], p[k * 3 + 2]]), u = b.map((v, k) => v - a[k]), v = c.map((x, k) => x - a[k]), n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]; s += n[0] * a[0] + n[1] * (a[1] - 1) + n[2] * (a[2] + 4); } if (s < 0) for (let i = from; i < f.length; i += 3) [f[i + 1], f[i + 2]] = [f[i + 2], f[i + 1]]; return f; }
/** Edges with skin on one side only that are not the rim of an eye or of the mouth: a whole head has none. */
export function holes(f) { const m = new Map(), key = (a, b) => a < b ? a * 65536 + b : b * 65536 + a; for (let i = 0; i < f.length; i += 3) for (const [a, b] of [[f[i], f[i + 1]], [f[i + 1], f[i + 2]], [f[i + 2], f[i]]]) m.set(key(a, b), (m.get(key(a, b)) ?? 0) + 1);
  const rim = new Set(); for (const l of [loop(EYE_R), loop(EYE_L), loop(LIPS_IN)]) l.forEach((a, i) => rim.add(key(a, l[(i + 1) % l.length]))); let n = 0; for (const [k, v] of m) if (v !== 2 && !(v === 1 && rim.has(k))) n++; return n; }

/** The face at one moment, by numbers from 0 to 1: blink, open (the mouth), smile, brow, round and wide (the lips). base is not changed. */
export function moved(base, e, out = Float64Array.from(base)) {
  out.set(base); const B = (i, k) => base[i * 3 + k];
  for (const o of [EYE_R, EYE_L]) { const shut = cl(o === EYE_L && e.wink ? 1 : e.blink ?? 0); if (shut > .01) for (let i = 0; i < 7; i++) { const u = o.up[i], l = o.low[i], y = lerp(B(l, 1), B(u, 1), .12), dy = (y - B(u, 1)) * shut; out[u * 3 + 1] += dy; out[u * 3 + 2] = lerp(B(u, 2), max(B(u, 2), B(l, 2)) + .12, shut); out[l * 3 + 1] += (y - B(l, 1)) * shut * .6; } }
  // at rest the lips lie on each other; the neutral head has them a little open
  const closed = 1 - cl((e.open ?? 0) * 3), my = (B(13, 1) + B(14, 1)) / 2; if (closed) { for (const [l, s] of [[LIPS_IN.up, 1], [LIPS_IN.low, -1]]) for (const i of l) out[i * 3 + 1] = lerp(B(i, 1), my + (B(78, 1) - my) * .5 * abs(B(i, 0) / (B(78, 0) || 1)) ** 2 + s * .015, closed); for (const i of LIPS_OUT) out[i * 3 + 1] += (my - B(i, 1)) * .14 * closed; }
  const open = cl(e.open ?? 0), smile = cl(e.smile ?? 0, -.5, 1), brow = e.brow ?? 0, cy = (B(13, 1) + B(14, 1)) / 2, w = abs(B(61, 0) - B(291, 0)) / 2;
  const round1 = cl(e.round ?? 0), wide = cl(e.wide ?? 0); if (round1 || wide) for (let i = 0; i < 468; i++) { const x = B(i, 0), j = i * 3, k = exp(-(((B(i, 1) - cy) / 1.7) ** 2)) * (1 - st(w * .9, w * 1.9, abs(x))); if (k > .01) { out[j] += x * k * (wide * .16 - round1 * .34); out[j + 2] += k * (round1 * .55 - wide * .08); } }      // lips made round or wide, for words
  if (open || smile || brow) for (let i = 0; i < 468; i++) { const x = B(i, 0), y = B(i, 1), a = abs(x), s = sign1(x), j = i * 3;
    if (open && y < cy + .01) { const low = LOWER.has(i) || y < cy - .15 ? 1 : 0; out[j + 1] -= low * open * 1.5 * (1 - st(2.6, 7.4, a)) * (y < cy - 1 ? 1 : st(w * 1.02, w * .25, a) * .5 + .5 * st(w, w * .8, a)); }
    if (smile) { const c = exp(-(((a - w) / 1.5) ** 2 + ((y - cy) / 1.4) ** 2)), ch = exp(-(((a - 4.3) / 1.6) ** 2 + ((y + 1.6) / 1.7) ** 2)); out[j] += s * c * smile * .5; out[j + 1] += c * smile * .55 + ch * smile * .35; out[j + 2] += ch * smile * .3 - c * smile * .2; }
    if (brow) out[j + 1] += brow * .5 * exp(-(((a - 3.6) / 3) ** 2 + ((y - 4.9) / 1.1) ** 2)); }
  return out;
}
const sign1 = x => x < 0 ? -1 : 1, LOWER = new Set([...LIPS_IN.low, 14]);
/** Mouth numbers for a line of text, twelve a second: a drawn way of speaking, not a match of sounds. */
export function mouth(text) { const out = []; for (const c of String(text).toLowerCase().slice(0, 400)) { const v = /[aeiouáéíóúअआइईउऊएऐओऔாேோ]/u.test(c) ? ({ a: 1, o: .8, e: .6, i: .4, u: .45 }[c] ?? .8) : /[bmp]/.test(c) ? 0 : /[\s.,!?;:]/.test(c) ? .02 : /\p{L}|\p{M}/u.test(c) ? .3 : 0; out.push(v); if (/[.!?;:,]/.test(c)) out.push(0, 0); } return out; }
