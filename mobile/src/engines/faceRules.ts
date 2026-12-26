// What the page of my own avatar may tell the app (backend/app/assets/eye/face.mjs). Everything is checked here; a message of another shape is thrown away, so no point of a face can come through. Pure, tested in test/myAvatar.test.ts.
import { cleanQuality, fromPhotos, NAMES, step, type Quality, type Recipe, type Seen } from '../lib/myAvatar';
export type FaceWhy = 'none' | 'many' | 'small' | 'dark' | 'turned' | 'photo' | ''; export type FaceNo = 'old' | 'files' | 'wait' | 'offline' | 'photo';
export type FaceSays = { t: 'ready'; gl: boolean; files: boolean } | { t: 'load'; a: number; b: number } | { t: 'face'; i: number; why: FaceWhy } | { t: 'made'; r: (was?: Recipe) => Recipe; q: Quality; seen: Seen } | { t: 'drawn'; holes: number } | { t: 'shot'; d: string } | { t: 'said' } | { t: 'no'; why: FaceNo };
export type FaceTell = { t: 'photo'; i: number; d: string } | { t: 'work' | 'forget' } | { t: 'look'; r: Recipe; wear: { main: string; trim: string; neck: string; drape?: string } | null; level: 1 | 2 } | { t: 'do'; e: { blink?: number; open?: number; smile?: number; brow?: number; yaw?: number; tilt?: number; wink?: boolean } } | { t: 'say'; l: string } | { t: 'run'; how: 'full' | 'save' | 'still' } | { t: 'turn'; by: number } | { t: 'shot'; w: number; mark?: string };
const num = (x: unknown): x is number => typeof x === 'number' && Number.isFinite(x), WHY: FaceWhy[] = ['none', 'many', 'small', 'dark', 'turned', 'photo', ''], NO: FaceNo[] = ['old', 'files', 'wait', 'offline', 'photo'];
export function readFace(raw: unknown): FaceSays | null {
  if (typeof raw !== 'string' || raw.length > 8_000_000) return null; if (raw.length > 6000 && !raw.startsWith('{"t":"shot"')) return null;
  let m: any; try { m = JSON.parse(raw); } catch { return null; } if (!m || typeof m !== 'object') return null;
  switch (m.t) {
    case 'ready': return { t: 'ready', gl: m.gl === true || m.gl === 1, files: m.files === true || m.files === 1 };
    case 'load': return num(m.a) && num(m.b) && m.b > 0 ? { t: 'load', a: Math.min(m.a, m.b), b: m.b } : null;
    case 'face': return Number.isInteger(m.i) && m.i >= 0 && m.i < 5 ? { t: 'face', i: m.i, why: WHY.includes(m.why) ? m.why : 'photo' } : null;
    case 'made': { const q = cleanQuality(m.q), s = m.seen; if (!q || !m.r || typeof m.r !== 'object') return null; const shape = Object.fromEntries(NAMES.map(n => [n, step(m.r.shape?.[n])])); return { t: 'made', r: was => fromPhotos({ ...m.r, shape }, was), q, seen: s && [s.uneven, s.eyes, s.px].every(num) ? { uneven: s.uneven, eyes: s.eyes, px: s.px } : null }; }
    case 'drawn': return num(m.holes) ? { t: 'drawn', holes: m.holes } : null;
    case 'shot': return typeof m.d === 'string' && /^data:image\/png;base64,[A-Za-z0-9+/=]+$/.test(m.d) ? { t: 'shot', d: m.d } : null;
    case 'said': return { t: 'said' };
    case 'no': return { t: 'no', why: NO.includes(m.why) ? m.why : 'files' };
    default: return null;
  }
}
export const faceAddress = (server: string): string => `${server.replace(/\/+$/, '')}/eye?do=face`;
