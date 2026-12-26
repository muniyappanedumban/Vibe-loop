// Weak signal (features.lowSignal, OFF; owner yes 26 Dec 2026): when the network is poor LoopVib itself becomes light: small pictures that grow when tapped, videos that wait for a tap, uploads in small pieces that go on
// where they stopped. How good the signal is, is known from how long our own answers take; nothing is measured on purpose, that would cost data. Pure (test/engines26f.test.ts).
export type Net = { on: boolean; kind?: string; gen?: string | null; saver?: boolean };
export type Level = 'good' | 'weak' | 'none';
export type Choice = 'auto' | 'on' | 'off';
export const FROM = ['2g', '3g', 'slow'] as const; export type From = typeof FROM[number];
/** The last answers of our server, in milliseconds; a failed one counts as three times the limit. */
export class Meter {
  private l: number[] = []; private weak = false; private until = 0; private limit: number;
  constructor(limit = 2500) { this.limit = limit; }
  set(limit: number) { this.limit = Math.max(500, limit); }
  answer(ms: number, ok: boolean, now: number) { this.l.push(ok ? Math.min(ms, this.limit * 3) : this.limit * 3); if (this.l.length > 6) this.l.shift(); if (this.l.length < 3) return; const s = [...this.l].sort((a, b) => a - b), mid = s[s.length >> 1]; if (!this.weak && mid > this.limit) { this.weak = true; this.until = now + 20_000; } else if (this.weak && now > this.until && mid < this.limit * 0.5) this.weak = false; }      // it doesn't jump to and fro: leaving takes clearly better answers
  get slow() { return this.weak; }
  /** Another network: what was measured on the last one says nothing about it. */
  fresh() { this.l = []; this.weak = false; }
}
export function levelOf(n: Net, slow: boolean, from: From): Level { if (!n.on) return 'none'; if (n.kind === 'cellular') { if (n.gen === '2g') return 'weak'; if (n.gen === '3g' && (from === '3g' || slow)) return 'weak'; } return slow && from !== '2g' ? 'weak' : 'good'; }
export const lightNow = (on: boolean, c: Choice, l: Level, saver = false): boolean => on && c !== 'off' && (c === 'on' || l === 'weak' || saver);
export const choiceOf = (v: unknown): Choice => v === 'on' || v === 'off' ? v : 'auto';
/** Pieces of an upload: small on a weak line, so that a dropped one costs seconds and not minutes. Always a multiple of 64 KB, never above what the server gave. */
export const pieceOf = (light: boolean, given: number) => light ? Math.min(given, 256 * 1024) : given;
/** How wide a picture is asked for: the admin's small width while light, unless the person tapped to see it well. */
export const widthOf = (light: boolean, asked: number, small: number, tapped = false) => light && !tapped ? Math.min(asked, small) : asked;
export const saved = (b: number) => b >= 1e6 ? `${Math.round(b / 1e5) / 10} MB` : `${Math.round(b / 1000)} KB`;
