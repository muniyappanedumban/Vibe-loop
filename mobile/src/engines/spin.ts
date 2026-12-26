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
