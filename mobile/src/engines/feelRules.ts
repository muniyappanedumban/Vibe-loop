// Five feelings (features.fiveFeels, OFF) and the mood wheel (features.moodWheel, OFF): the rules. No phone and no network here (test/look27b.test.ts).
/** A like with a feeling: the keys the server knows (user_app.FEELS). */
export const FEELS = ['f_obsessed', 'f_iconic', 'f_crying', 'f_calm', 'f_unreal'] as const;
export const isFeel = (k?: string | null): boolean => (FEELS as readonly string[]).includes(k ?? '');
/** The feelings staff left on; none left: none, the plain like stays. */
export const feelsOn = (ids: readonly string[]) => FEELS.filter(k => ids.includes(k.slice(2)));
const mod = (v: number, n: number) => ((v % n) + n) % n;
/** Which of `n` moods stands at the top when the ring is turned by `deg` (clockwise is more). */
export const atTop = (deg: number, n: number): number => mod(Math.round(-deg / (360 / n)), n);
/** The nearest turn, from where the ring is now, that brings mood `i` to the top: it never goes the long way round. */
export const turnTo = (deg: number, i: number, n: number): number => { const want = -i * 360 / n, d = mod(want - deg + 180, 360) - 180; return deg + d; };
/** The angle of a finger seen from the middle, and how far it went since the last look (also across the top). */
export const angle = (x: number, y: number) => Math.atan2(y, x) * 180 / Math.PI;
export const went = (from: number, to: number) => mod(to - from + 180, 360) - 180;
/** A piece of the ring: middle radius r, from angle a to b (0 = top, clockwise). */
export const piece = (c: number, r: number, a: number, b: number): string => { const p = (d: number) => `${(c + r * Math.sin(d * Math.PI / 180)).toFixed(2)} ${(c - r * Math.cos(d * Math.PI / 180)).toFixed(2)}`; return `M${p(a)}A${r} ${r} 0 ${b - a > 180 ? 1 : 0} 1 ${p(b)}`; };
export const WHEEL = ['#D6246E', '#1F5FE0', '#B45309', '#0F766E', '#7C3AED', '#BE3A1E'];
/** No two neighbours have the same colour, also where the ring closes. */
export const tint = (i: number, n: number) => (i === n - 1 && n % WHEEL.length === 1 ? WHEEL[2]! : WHEEL[i % WHEEL.length]!);
