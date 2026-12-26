// Make space on the phone (features.spaceSaver, OFF; owner yes 26 Dec 2026): finds the nine photos that are nearly the same and shows the best one, blurred and dark photos, old screenshots and very big videos. It only
// ever proposes: nothing is deleted before the person ticks it and the phone itself asks again. The photos are looked at on the phone and go nowhere. Pure (test/engines26f.test.ts).
export type Shot = { id: string; ms: number; w: number; h: number; name?: string; video?: boolean; sec?: number; bytes?: number };
export type Marks = { print: string; sharp: number; light: number; flat: number };
export const SEEN = 32;
/** A small grey picture (SEEN × SEEN) from the numbers of a photo. */
export function grey(d: ArrayLike<number>, w: number, h: number): Float32Array { const out = new Float32Array(SEEN * SEEN); for (let y = 0; y < SEEN; y++) for (let x = 0; x < SEEN; x++) { const x0 = Math.floor(x * w / SEEN), x1 = Math.max(x0 + 1, Math.floor((x + 1) * w / SEEN)), y0 = Math.floor(y * h / SEEN), y1 = Math.max(y0 + 1, Math.floor((y + 1) * h / SEEN)); let s = 0, n = 0; for (let j = y0; j < y1; j++) for (let i = x0; i < x1; i++) { const p = (j * w + i) * 4; s += 0.299 * d[p] + 0.587 * d[p + 1] + 0.114 * d[p + 2]; n++; } out[y * SEEN + x] = s / n; } return out; }
const SIDE = 12;
/** What is remembered of a photo: a tiny picture of 12 × 12 in sixteen greys without how light it was, how sharp its edges are, how light it is, and whether there is anything on it at all. */
export function marksOf(d: ArrayLike<number>, w: number, h: number): Marks {
  const g = grey(d, w, h), t: number[] = []; for (let y = 0; y < SIDE; y++) for (let x = 0; x < SIDE; x++) { const x0 = Math.floor(x * SEEN / SIDE), x1 = Math.ceil((x + 1) * SEEN / SIDE), y0 = Math.floor(y * SEEN / SIDE), y1 = Math.ceil((y + 1) * SEEN / SIDE); let s = 0; for (let j = y0; j < y1; j++) for (let i = x0; i < x1; i++) s += g[j * SEEN + i]; t.push(s / ((x1 - x0) * (y1 - y0))); }
  const m = t.reduce((a, b) => a + b, 0) / t.length, spread = Math.sqrt(t.reduce((a, b) => a + (b - m) ** 2, 0) / t.length), print = t.map(v => Math.max(0, Math.min(15, Math.round(7.5 + (v - m) / Math.max(2, spread) * 3))).toString(16)).join('');
  // How sharp: where light changes strongly, does it change from one point to the next, or slowly? A plain wall or a clear sky has no such places and is not called blurred.
  const l = (i: number) => 0.299 * d[i * 4] + 0.587 * d[i * 4 + 1] + 0.114 * d[i * 4 + 2], at: { range: number; edge: number }[] = []; for (let by = 1; by + 9 < h; by += 8) for (let bx = 1; bx + 9 < w; bx += 8) { let lo = 255, hi = 0, e = 0; for (let y = by; y < by + 8; y++) for (let x = bx; x < bx + 8; x++) { const i = y * w + x, c = l(i), v = Math.max(Math.abs(2 * c - l(i - 1) - l(i + 1)), Math.abs(2 * c - l(i - w) - l(i + w))); if (c < lo) lo = c; if (c > hi) hi = c; if (v > e) e = v; } at.push({ range: hi - lo, edge: e }); }
  const big = at.reduce((a, b) => Math.max(a, b.range), 0), strong = at.filter(b => b.range >= Math.max(28, big * 0.4)).map(b => b.edge / b.range).sort((a, b) => a - b); return { print, sharp: strong.length < 3 ? 1 : Math.round(strong[Math.floor(strong.length * 0.7)] * 100) / 100, light: Math.round(m), flat: Math.round(spread * 10) / 10 };
}
/** The tiny picture as numbers. The last few thousand are remembered: each is compared many times. */
const known = new Map<string, Float32Array>(); const nums = (a: string) => { let v = known.get(a); if (!v) { if (known.size > 4000) known.clear(); v = Float32Array.from(a, c => parseInt(c, 16)); known.set(a, v); } return v; };
const likeness = (p: Float32Array, q: Float32Array, dx: number, dy: number) => { let n = 0, x = 0, y = 0, xx = 0, yy = 0, xy = 0; for (let j = Math.max(0, dy); j < SIDE + Math.min(0, dy); j++) for (let i = Math.max(0, dx); i < SIDE + Math.min(0, dx); i++) { const u = p[j * SIDE + i], v = q[(j - dy) * SIDE + i - dx]; n++; x += u; y += v; xx += u * u; yy += v * v; xy += u * v; } return (n * xy - x * y) / (Math.sqrt((n * xx - x * x) * (n * yy - y * y)) || 1); };
/** How much two photos differ: 0 the same, 1 nothing in common. The hand may have moved a little between them; two that have nothing in common are not looked at more closely. */
export function apart(a: string, b: string): number { const p = nums(a), q = nums(b); let best = likeness(p, q, 0, 0); if (best > 0.3) for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) if (dx || dy) best = Math.max(best, likeness(p, q, dx, dy)); return Math.round((1 - best) * 1000) / 1000; }
export type Group = { kind: 'same'; keep: string; rest: string[] };
/** Photos taken within `minutes` of each other that look alike: the sharpest, best lit one stays. */
export function alike(shots: Shot[], marks: Record<string, Marks | undefined>, minutes = 10, most = 0.18): Group[] {
  const l = shots.filter(s => !s.video && marks[s.id] && !isShot(s)).sort((a, b) => a.ms - b.ms), used = new Set<string>(), out: Group[] = [];
  for (let i = 0; i < l.length; i++) { if (used.has(l[i].id)) continue; const g = [l[i]]; for (let j = i + 1; j < l.length && l[j].ms - g[g.length - 1].ms <= minutes * 60_000; j++) if (!used.has(l[j].id) && l[j].w / l[j].h / (l[i].w / l[i].h) > 0.9 && l[j].w / l[j].h / (l[i].w / l[i].h) < 1.1 && marks[l[i].id]!.flat > 4 && g.some(x => apart(marks[x.id]!.print, marks[l[j].id]!.print) <= most)) g.push(l[j]); if (g.length < 2) continue; for (const x of g) used.add(x.id); const s = [...g].sort((a, b) => points(marks[b.id]!) - points(marks[a.id]!) || b.w * b.h - a.w * a.h); out.push({ kind: 'same', keep: s[0].id, rest: s.slice(1).map(x => x.id) }); }
  return out;
}
const points = (m: Marks) => Math.min(3, m.sharp) - Math.max(0, 60 - m.light) / 40 - Math.max(0, m.light - 200) / 40;
export const isBlurred = (m: Marks) => m.sharp < 0.26;
export const isDark = (m: Marks) => m.light < 14 && m.flat < 9;
/** A picture of the glass itself: by its name, which every phone writes. */
export const isShot = (s: Shot) => /screen[ _-]?(shot|cap)|स्क्रीन/i.test(s.name ?? '');
export const KINDS = ['same', 'blurred', 'dark', 'screenshots', 'videos', 'leftovers'] as const; export type Kind = typeof KINDS[number];
export type Found = { same: Group[]; blurred: string[]; dark: string[]; screenshots: string[]; videos: string[] };
/** What may be proposed. A photo is proposed once, under the first heading that fits; what was taken in the last day never is. */
export function find(shots: Shot[], marks: Record<string, Marks | undefined>, may: readonly Kind[], now: number, bigSec = 60, oldDays = 30): Found {
  const old = shots.filter(s => now - s.ms > 86_400_000), same = may.includes('same') ? alike(old, marks) : [], taken = new Set(same.flatMap(g => [g.keep, ...g.rest])), left = old.filter(s => !taken.has(s.id)), pic = left.filter(s => !s.video), pick = (k: Kind, is: (s: Shot) => boolean) => { if (!may.includes(k)) return []; const l = pic.filter(s => !taken.has(s.id) && is(s)); for (const s of l) taken.add(s.id); return l.map(s => s.id); };
  const dark = pick('dark', s => !!marks[s.id] && !isShot(s) && isDark(marks[s.id]!)), blurred = pick('blurred', s => !!marks[s.id] && !isShot(s) && isBlurred(marks[s.id]!)), screenshots = pick('screenshots', s => isShot(s) && now - s.ms > oldDays * 86_400_000); return { same, blurred, dark, screenshots, videos: may.includes('videos') ? left.filter(s => s.video && (s.sec ?? 0) >= bigSec).sort((a, b) => bytesOf(b) - bytesOf(a)).map(s => s.id) : [] };
}
/** How much a photo or a video takes: the phone's own number, else a careful guess. */
export const bytesOf = (s: Shot) => s.bytes ?? (s.video ? Math.round((s.sec ?? 0) * Math.max(0.35, s.w * s.h / 1e6 * 0.9) * 1e6) : Math.round(s.w * s.h * 0.28));
export const total = (ids: Iterable<string>, by: Map<string, Shot>) => { let n = 0; for (const i of ids) { const s = by.get(i); if (s) n += bytesOf(s); } return n; };
export const size = (b: number) => b >= 1e9 ? { n: Math.round(b / 1e8) / 10, u: 'GB' as const } : { n: b >= 1e6 ? Math.round(b / 1e6) : Math.max(b > 0 ? 0.1 : 0, Math.round(b / 1e5) / 10), u: 'MB' as const };
export type Loose = { uri: string; name: string; ms: number; bytes: number };
/** Every file name that a waiting message, a draft or anything else kept by the app still speaks of. */
export function namesIn(kept: (string | null | undefined)[]): Set<string> { const out = new Set<string>(); for (const v of kept) for (const m of (v ?? '').matchAll(/[^\s"'\\/?#&=<>]+\.[A-Za-z0-9]{2,5}(?![A-Za-z0-9])/g)) { out.add(m[0]); try { out.add(decodeURIComponent(m[0])); } catch { /* not written that way */ } } return out; }
/** The app's own files that nobody needs any more: older than a day, and no message, draft or upload speaks of them. */
export const leftovers = (files: Loose[], named: Set<string>, now: number) => files.filter(f => f.ms > 0 && now - f.ms > 86_400_000 && f.bytes > 0 && !named.has(f.name));
/** What is remembered of a photo, short: tiny picture, sharpness, light, flatness, size. */
export const packMarks = (m: Marks, bytes?: number) => [m.print, m.sharp, m.light, m.flat, bytes ?? 0].join('|');
export function readMarks(v: unknown): { m: Marks; bytes?: number } | null { const p = typeof v === 'string' ? v.split('|') : []; if (p.length !== 5 || !/^[0-9a-f]{144}$/.test(p[0]) || p.slice(1).some(x => !isFinite(Number(x)))) return null; return { m: { print: p[0], sharp: Number(p[1]), light: Number(p[2]), flat: Number(p[3]) }, bytes: Number(p[4]) || undefined }; }
