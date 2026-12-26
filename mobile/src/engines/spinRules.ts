// Turn it round (features.spinView, OFF; owner yes 26 Dec 2026): a seller takes 8 to 36 photos while going round a thing; the buyer turns it with a finger. No 3D file, no special camera. Pure (test/engines26f.test.ts).
export const LEAST = 8, STOPS = [8, 12, 16, 24, 36] as const;
export const mostOf = (limit: number) => Math.max(LEAST, Math.min(36, Math.round(limit) || 24));
/** The photo for a finger that moved `dx` over a picture `width` wide: one full width is one turn. */
export const frameAt = (from: number, dx: number, width: number, n: number) => n < 2 ? 0 : (((from - Math.round(dx / Math.max(1, width) * n)) % n) + n) % n;
/** After letting go it glides on and comes to rest on a photo: how far it goes, in photos, and how long it takes. */
export function glide(speed: number, width: number, n: number, still: boolean): { frames: number; ms: number } { if (still || Math.abs(speed) < 0.25) return { frames: 0, ms: 0 }; const f = Math.max(-n, Math.min(n, -speed * 260 / Math.max(1, width) * n)); return { frames: Math.round(f), ms: Math.round(Math.min(1400, 350 + Math.abs(f) * 60)) }; }
export const eased = (t: number) => 1 - (1 - Math.max(0, Math.min(1, t))) ** 3;
/** The order in which photos are fetched: the first one, then every eighth, fourth, second … so that it can be turned roughly after a moment and finely a little later. */
export function order(n: number): number[] { const out: number[] = [], has = new Set<number>(); for (let step = 8; step >= 1; step = step >> 1) for (let i = 0; i < n; i += step) if (!has.has(i)) { has.add(i); out.push(i); } return out; }
/** The nearest photo that is already here, so that a turn never shows an empty place. */
export function shown(want: number, ready: ReadonlySet<number>, n: number): number | null { if (!ready.size) return null; for (let d = 0; d <= n / 2 + 1; d++) for (const i of [((want + d) % n + n) % n, ((want - d) % n + n) % n]) if (ready.has(i)) return i; return null; }
/** Checks a set of photos before it is sent: enough of them, all of one shape, and none twice in a row. */
export function fault(l: { w: number; h: number; uri: string }[], most: number): 'few' | 'many' | 'shape' | 'twice' | null { if (l.length < LEAST) return 'few'; if (l.length > most) return 'many'; const r = l[0].w / l[0].h; if (l.some(p => Math.abs(p.w / p.h / r - 1) > 0.02)) return 'shape'; if (new Set(l.map(p => p.uri)).size < l.length) return 'twice'; return null; }
export const degrees = (i: number, n: number) => Math.round(i * 360 / Math.max(1, n));

// Taking the photos.
type V3 = [number, number, number];
/** The phone's own turning in degrees a second as x, y, z: iPhones and Androids name the three numbers in another order. */
export const axesOf = (r: { alpha?: number | null; beta?: number | null; gamma?: number | null } | null | undefined, os: string): V3 => { const a = Number(r?.alpha) || 0, b = Number(r?.beta) || 0, c = Number(r?.gamma) || 0; return os === 'ios' ? [c, b, a] : [a, b, c]; };
/** How fast one walks round the thing, in degrees a second: the turning about the upright line, however the phone is held. `pull` says where down is. */
export function roundSpeed(pull: V3, turn: V3): number { const g = Math.hypot(...pull); return g < 0.05 ? 0 : (pull[0] * turn[0] + pull[1] * turn[1] + pull[2] * turn[2]) / g; }
/** Walking round: is the next photo due? The first at once, each other one when the next step of the circle is reached, whichever way one walks. */
export const due = (angle: number, have: number, n: number): boolean => have < n && (have === 0 || Math.abs(angle) >= have * 360 / n - 1.5);
/** Faster than this the photos get blurred (degrees a second). */
export const TOO_FAST = 45;
/** Turning the thing on a plate: first a moment to turn it a little, then a moment in which it stands still, then the photo. `ms` counts from the last photo. */
export function plateBeat(ms: number, every: number): { part: 'turn' | 'still' | 'photo'; share: number } { const all = every * 1000, half = all * 0.55; return ms >= all ? { part: 'photo', share: 1 } : ms < half ? { part: 'turn', share: ms / half } : { part: 'still', share: (ms - half) / (all - half) }; }
/** Fewer photos for a weak phone or a slow connection: every second one, never under the least. */
export const lighter = (l: string[], light: boolean): string[] => (light && l.length >= LEAST * 2 ? l.filter((_, i) => i % 2 === 0) : l);
/** The middle part of a photo in the shape of the first one: x, y, width and height. */
export function middle(w: number, h: number, ratio: number): { x: number; y: number; w: number; h: number } { if (!(ratio > 0) || Math.abs(w / h / ratio - 1) < 0.01) return { x: 0, y: 0, w, h }; const nw = w / h > ratio ? Math.round(h * ratio) : w, nh = w / h > ratio ? h : Math.round(w / ratio); return { x: Math.floor((w - nw) / 2), y: Math.floor((h - nh) / 2), w: nw, h: nh }; }
/** The smallest size of photo the camera offers whose long side is still large enough: a smaller file is ready sooner. undefined = as the camera likes. */
export function sizeFor(sizes: string[], least: number): string | undefined { const l = sizes.map(s => ({ s, m: /^(\d+)x(\d+)$/.exec(s) })).filter(x => x.m).map(x => ({ s: x.s, a: Math.max(+x.m![1], +x.m![2]), r: Math.max(+x.m![1], +x.m![2]) / Math.min(+x.m![1], +x.m![2]) })).filter(x => x.a >= least); const same = l.filter(x => Math.abs(x.r - 4 / 3) < 0.03); return (same.length ? same : l).sort((a, b) => a.a - b.a)[0]?.s; }
/** Where the knob stands on the plate under the thing: a flat ellipse seen from the front, 0 = in front. */
export const knob = (i: number, n: number, rx: number, ry: number): [number, number] => { const a = 2 * Math.PI * i / Math.max(1, n); return [Math.sin(a) * rx, Math.cos(a) * ry]; };
