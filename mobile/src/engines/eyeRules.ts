// What the camera page may tell the app (backend/app/assets/eye/eye.mjs). Everything is checked here: a message of another shape is thrown away. Pure, tested in test/eye.test.ts.
export type Why = 'old' | 'files' | 'wait' | 'camera' | 'busy' | 'nocamera' | 'offline' | 'photo';
export type Hand = { t: 'hand'; n: string; s: number; x: number; y: number; w: number; o: number };
export type Seen = { t: 'load'; a: number; b: number } | { t: 'ready' } | { t: 'bye' } | Hand | { t: 'pose'; p: number[] } | { t: 'name'; k: string; l: [string, number][]; photo: boolean } | { t: 'slow'; ms: number } | { t: 'no'; why: Why };
export type Tell = { t: 'stop' | 'go' | 'flip' } | { t: 'want'; k: string } | { t: 'photo'; d: string } | { t: 'paint'; c: string; bad: number[] };
const WHY: Why[] = ['old', 'files', 'wait', 'camera', 'busy', 'nocamera', 'offline', 'photo'], POINTS = 33 * 4;
const num = (x: unknown): x is number => typeof x === 'number' && Number.isFinite(x);

export function readSeen(raw: unknown): Seen | null {
  if (typeof raw !== 'string' || raw.length > 20_000) return null;
  let m: any; try { m = JSON.parse(raw); } catch { return null; }
  if (!m || typeof m !== 'object') return null;
  switch (m.t) {
    case 'ready': case 'bye': return { t: m.t };
    case 'load': return num(m.a) && num(m.b) && m.b > 0 ? { t: 'load', a: Math.min(m.a, m.b), b: m.b } : null;
    case 'slow': return num(m.ms) ? { t: 'slow', ms: m.ms } : null;
    case 'no': return { t: 'no', why: WHY.includes(m.why) ? m.why : 'files' };
    case 'hand': return typeof m.n === 'string' && [m.s, m.x, m.y, m.w, m.o].every(num) ? { t: 'hand', n: m.n.slice(0, 24), s: m.s, x: m.x, y: m.y, w: m.w, o: m.o } : null;
    case 'pose': return Array.isArray(m.p) && (m.p.length === 0 || m.p.length === POINTS) && m.p.every(num) ? { t: 'pose', p: m.p } : null;
    case 'name': return Array.isArray(m.l) && typeof m.k === 'string' ? { t: 'name', k: m.k.slice(0, 12), photo: m.photo === 1, l: m.l.filter((x: any) => Array.isArray(x) && typeof x[0] === 'string' && num(x[1])).slice(0, 3).map((x: any) => [x[0].slice(0, 120), x[1]]) } : null;
    default: return null;
  }
}
/** The words that go into the page: as data, never as code. */
export const tellCode = (m: object): string => `window.eye&&window.eye(${JSON.stringify(m).replace(/</g, '\\u003c').replace(/\u2028/g, '\\u2028').replace(/\u2029/g, '\\u2029')});true;`;
export const eyeAddress = (server: string, look: 'hand' | 'pose' | 'name', o: { back?: boolean; kind?: string; photo?: boolean } = {}): string => `${server.replace(/\/+$/, '')}/eye?do=${look}${o.back ? '&cam=back' : ''}${o.kind ? `&kind=${encodeURIComponent(o.kind)}` : ''}${o.photo ? '&photo=1' : ''}`;
/** Only the camera page itself may open in it. */
export const staysInEye = (server: string, url: string): boolean => url === 'about:blank' || url.startsWith(`${server.replace(/\/+$/, '')}/eye?`);
/** How far the files are, in whole per cent. */
export const far = (a: number, b: number): number => (b > 0 ? Math.max(0, Math.min(100, Math.floor((a / b) * 100))) : 0);
