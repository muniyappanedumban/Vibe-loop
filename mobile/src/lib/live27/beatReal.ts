// Music and dance of the live engines: what a line of notes, a body and a voice become (pure, test/live27.beat.test.ts). Nothing here is kept or sent.
import { LINE_STEPS } from '../../engines/core';

export const LINE_SEC = 12, LINE_LEAST = 8, STEP_SEC = LINE_SEC / LINE_STEPS, LOW = 82.41;      // the lowest place of a line is E2
const middle = (l: number[]): number => { const s = [...l].sort((a, b) => a - b); return s[s.length >> 1]; };
export const semis = (hz: number): number => 12 * Math.log2(hz / LOW);
/** The same note in the octave nearest to `to`: a deep and a high voice can follow the same line. */
export const near = (semi: number, to: number): number => semi + 12 * Math.round((to - semi) / 12);
/** What was heard (second, Hz) as 48 heights, -1 = silence. Only the shape stays: moved by whole octaves to the middle. null: too little was sung. */
export function lineOf(heard: { at: number; hz: number }[]): number[] | null {
  const box: number[][] = Array.from({ length: LINE_STEPS }, () => []); for (const h of heard) { const i = Math.floor(h.at / STEP_SEC); if (i >= 0 && i < LINE_STEPS && h.hz > 60 && h.hz < 1200) box[i].push(semis(h.hz)); }
  const has = box.filter(b => b.length).map(middle); if (has.length < LINE_LEAST) return null; const m = middle(has), up = 12 * Math.round((17 - m) / 12);
  return box.map(b => (b.length ? Math.max(0, Math.min(35, Math.round(near(middle(b), m) + up))) : -1));      // a slip of a whole octave is the listener's, not the singer's
}
export const midOf = (line: number[]): number => middle(line.filter(v => v >= 0));
/** Where a voice stands in the picture, 0 (bottom) to 1 (top), the way the page draws the line (g_craft.js, duet). `sec`: how far the line is. */
export function placeOf(line: number[], hz: number, sec: number): number {
  const m = midOf(line), i = Math.max(0, Math.min(LINE_STEPS - 1, Math.floor(sec / STEP_SEC))), want = line[i] >= 0 ? line[i] : line.slice(i).find(v => v >= 0) ?? m; return Math.max(0, Math.min(1, (136 + (near(semis(hz), want) - m) * 11.5) / 270));
}

/** Hands and feet of the figure from the 33 points of a body (poseRules.ts: x, y, z in mm, seen in %), as in a mirror. null while a hand or a foot is not seen. */
export function limbs(p: number[]): [number, number][] | null {
  const at = (i: number) => ({ x: p[i * 4], y: p[i * 4 + 1], ok: p[i * 4 + 3] >= 45 }), side = (from: number, to: number, x: number, y: number, k: number): [number, number] | null => { const a = at(from), b = at(to); return a.ok && b.ok ? [Math.round(x - (b.x - a.x) * k), Math.round(y + (b.y - a.y) * k)] : null; };
  if (p.length < 33 * 4) return null; const l = [side(11, 15, 152, 200, 0.23), side(12, 16, 208, 200, 0.23), side(23, 27, 164, 292, 0.155), side(24, 28, 196, 292, 0.155)]; return l.every(Boolean) ? (l as [number, number][]) : null;
}

export const SOUND_MOST = 2_900_000;      // bytes: as text it must stay under what the page takes
/** A sound file (base64) as the text the page opens. The kind is only a label: the phone reads the file itself. */
export const soundText = (b64: string, mime?: string | null): string => { const m = String(mime ?? '').split(';')[0].trim().toLowerCase(); return `data:${/^audio\/[a-z0-9.+-]{1,40}$/.test(m) ? m : 'audio/mp4'};base64,${b64}`; };
/** As many voices as fit into one message to the page, mine first. */
export function voicesFor<V extends { mine: boolean; sound: string }>(l: V[], most = 3_800_000): V[] { let n = 0; return [...l].sort((a, b) => Number(b.mine) - Number(a.mine)).filter(v => (n + v.sound.length <= most ? (n += v.sound.length, true) : false)); }

/** Asks again while the answer is "still being checked" (409, code checking): every three seconds, for about two minutes, as long as somebody waits. Any other answer comes through at once. */
export async function untilChecked<R>(ask: () => Promise<R>, waiting: () => void, on: () => boolean, rest = (ms: number) => new Promise<void>(ok => setTimeout(ok, ms)), most = 40): Promise<R> {
  for (let i = 0; ; i++) { try { return await ask(); } catch (e: any) { if (e?.body?.detail?.code !== 'checking' || i >= most || !on()) throw e; waiting(); await rest(3000); if (!on()) throw e; } }
}
