// The calls this phone is in (owner 15 Dec, screens 28 and 30): the call on screen, one on hold behind it, a second person ringing, and whether the call is small.
// Pure steps first (test/callLines.test.ts), then the store. CallHost draws it.
import { create } from 'zustand';
export type Line = { key: string; params: any };
export type Lines = { lines: Line[]; mini: boolean; second: any | null };
export const NONE: Lines = { lines: [], mini: false, second: null };
let n = 0;
const keyOf = (p: any): string => p?.incoming?.callId ?? p?.callId ?? `out${++n}`;
/** busy: this phone is in a call right now. Asking for another call then only brings the running one back; otherwise what is left of an ended call goes. */
export const opened = (s: Lines, params: any, busy: boolean): Lines => {
  if (busy && s.lines.length) return { ...s, mini: false };
  const key = keyOf(params); return { ...s, mini: false, lines: [{ key, params }] };
};
export const rang = (s: Lines, ev: any): Lines => (s.second && s.second.callId !== ev.callId ? s : { ...s, second: ev });
/** The second person gave up, was answered on another phone, or was declined. */
export const secondOver = (s: Lines, callId?: string): Lines => (s.second && (!callId || s.second.callId === callId) ? { ...s, second: null } : s);
/** The second call comes to the front and answers itself; the first one, behind it, goes on hold (or was ended by the caller of this). */
export const secondIn = (s: Lines): Lines => (s.second ? { mini: false, second: null, lines: [...s.lines, { key: s.second.callId, params: { incoming: s.second, auto: true } }] } : s);
export const closed = (s: Lines, key: string): Lines => { const lines = s.lines.filter(l => l.key !== key); return { ...s, lines, mini: lines.length ? s.mini : false }; };
export const swapped = (s: Lines, key: string, params: any): Lines => ({ ...s, lines: s.lines.map(l => (l.key === key ? { key: keyOf(params), params } : l)) });

export const useLines = create<Lines>(() => NONE);
export const setLines = (f: (s: Lines) => Lines) => useLines.setState(f);
/** "End" of a running call, from outside its page. */
export const enders = new Map<string, () => void>();

/** Where a dragged window rests: fully on the screen, below the clock and above the bottom edge. */
export const inside = (x: number, y: number, w: number, h: number, W: number, H: number, top = 48, bottom = 90, gap = 10) =>
  ({ x: Math.max(gap, Math.min(W - w - gap, x)), y: Math.max(top, Math.min(Math.max(top, H - h - bottom), y)) });
