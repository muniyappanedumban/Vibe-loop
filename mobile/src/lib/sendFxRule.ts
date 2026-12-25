// Send effects (owner 26 Dec, features.chatSendFx, OFF): the rules that decide when one plays. Pure, no React, tested.
// An effect plays once, on the message that just arrived or was just sent here. Scrolling back to it, opening the chat again or
// drawing the list again never replays it (the prototype's old bug: every past effect replayed with each new message).

/** How new a message must be to play its effect (a little slack for the phone's clock against the server's). */
export const FRESH_MS = 8000;
const played = new Set<string>();
/** true once per message id, and only while it is fresh; the first look at an old message marks it as done for good. */
export function fxFresh(id: string, at: number, now: number = Date.now()): boolean {
  if (!id || played.has(id)) return false;
  played.add(id);
  if (played.size > 4000) played.delete(played.values().next().value as string);
  return Number.isFinite(at) && now - at < FRESH_MS && now - at > -60_000;
}
/** For tests only. */
export const fxForget = () => played.clear();

// The hide group (foggy, scratch_ticket, two_thumbs, mirror_note, candle_read, ribbon_box): the words stay hidden until this person opens them
// on this phone, by the gesture, a single tap or the screen reader's activate. Not extra private: the message is stored like any other.
const opened = new Set<string>(); const openSubs = new Set<() => void>();
export const isOpened = (id: string): boolean => opened.has(id);
export function openHushed(id: string) { if (opened.has(id)) return; opened.add(id); openSubs.forEach(f => f()); }
export function onOpened(f: () => void): () => void { openSubs.add(f); return () => { openSubs.delete(f); }; }

// A quote was tapped: the original shakes for 700 ms where it is.
export const QUOTE_SHAKE_MS = 700;
const shakeSubs = new Set<(id: string) => void>();
export function shakeMsg(id: string) { shakeSubs.forEach(f => f(id)); }
export function onShake(f: (id: string) => void): () => void { shakeSubs.add(f); return () => { shakeSubs.delete(f); }; }

// Falling mood emoji: one layer per open chat listens; the bubble that plays an effect asks for them.
export type RainAsk = { set: string[]; mix: boolean; n: number };
const rainSubs = new Set<(a: RainAsk) => void>();
export function askRain(a: RainAsk) { if (a.set.length && a.n > 0) rainSubs.forEach(f => f(a)); }
export function onRain(f: (a: RainAsk) => void): () => void { rainSubs.add(f); return () => { rainSubs.delete(f); }; }

/** How many may still fall: never more than `max` at once on the screen. */
export const rainRoom = (want: number, live: number, max: number): number => Math.max(0, Math.min(want, max - live));

/** The quoted words: 140 characters at most, cut at a space when one is near, never inside a mood token. */
export function excerpt(s: string, max = 140): string {
  const t = (s ?? '').replace(/\s+/g, ' ').trim(); if (t.length <= max) return t;
  let cut = t.slice(0, max);
  const open = cut.lastIndexOf(':'); if (open > max - 40 && (cut.slice(open).match(/:/g) ?? []).length === 1 && /^:[a-z_-]*$/.test(cut.slice(open))) cut = cut.slice(0, open);
  const sp = cut.lastIndexOf(' '); if (sp > max - 30) cut = cut.slice(0, sp);
  return cut.trimEnd() + '…';
}

// "Heavy" lands so hard that the chat shakes: every bubble on screen listens and shakes a little, once.
export const QUAKE_MS = 420;
const quakeSubs = new Set<() => void>();
export function chatQuake() { quakeSubs.forEach(f => f()); }
export function onQuake(f: () => void): () => void { quakeSubs.add(f); return () => { quakeSubs.delete(f); }; }

// Wipe and rub veils (foggy, scratch_ticket, candle_read): a grid of covers; a finger clears the cell under it; past a share, the message opens.
export const OPEN_SHARE = 0.55;
/** The cell under (x, y) in a cols x rows grid over w x h, or -1 outside. */
export function cellAt(x: number, y: number, w: number, h: number, cols: number, rows: number): number {
  if (!(w > 0 && h > 0) || x < 0 || y < 0 || x >= w || y >= h) return -1;
  return Math.floor((y / h) * rows) * cols + Math.floor((x / w) * cols);
}
/** The cells a finger clears: the one under it and its neighbours on the same row (a finger is wider than a cell). */
export function wipe(cleared: readonly boolean[], at: number, cols: number): boolean[] {
  if (at < 0 || at >= cleared.length) return cleared as boolean[];
  const out = cleared.slice(); const row = Math.floor(at / cols);
  for (const k of [at - 1, at, at + 1]) if (k >= 0 && k < out.length && Math.floor(k / cols) === row) out[k] = true;
  return out;
}
export const clearedShare = (cleared: readonly boolean[]): number => (cleared.length ? cleared.filter(Boolean).length / cleared.length : 0);

// Letter and word effects: the words of a message, each a list of units (a letter, or a whole mood token), never more than the caps.
export const LETTER_MAX = 80;
export const WORD_MAX = 40;
export type FxUnit = { s: string; tok: boolean };
const TOK = /^:(?:i_)?[a-z]+-[a-z]+-[a-z]+:$/;
/** Lines of words of units. A token stays one unit; anything past the caps comes back as null (the bubble then plays without letters). */
export function fxWords(text: string, by: 'letter' | 'word'): FxUnit[][][] | null {
  const lines = (text ?? '').split('\n').map(l => l.split(/\s+/).filter(Boolean));
  const words = lines.flat(); if (!words.length || words.length > WORD_MAX) return null;
  const unit = (w: string): FxUnit[] => (by === 'word' ? [{ s: w, tok: TOK.test(w) }] : w.split(/(:(?:i_)?[a-z]+-[a-z]+-[a-z]+:)/).filter(Boolean).flatMap(p => (TOK.test(p) ? [{ s: p, tok: true }] : Array.from(p).map(s => ({ s, tok: false })))));
  const out = lines.map(l => l.map(unit));
  if (by === 'letter' && out.flat(2).length > LETTER_MAX) return null;
  return out;
}
/** A steady "random" number in [0, 1) for unit k, so a letter flies from the same place on every draw. */
export const steady = (k: number): number => { const x = Math.sin(k * 12.9898 + 78.233) * 43758.5453; return x - Math.floor(x); };

// Magic words (features.chatMagicWords, child of chatSendFx, OFF): a phrase the admin listed plays one effect full screen, on arrival only, at most
// once per message, never inside a hidden message until it is opened. Whole words, any case, after NFC normalisation; mood tokens never match.
export type MagicHit = { phrase: string; fx: string; lang?: string };
let WORD: RegExp;
try { WORD = new RegExp('[\\p{L}\\p{N}\\p{M}_\\u200c\\u200d]', 'u'); } catch { WORD = /[A-Za-z0-9_\u00c0-\u024f\u0300-\u036f\u0370-\u052f\u0600-\u06ff\u0900-\u0dff\u200c\u200d]/; }
const norm = (s: string) => (s ?? '').normalize('NFC').replace(/:(?:i_)?[a-z]+-[a-z]+-[a-z]+:/g, ' ').toLowerCase().replace(/\s+/g, ' ').trim();
/** The first row that is on, whose effect is switched on, and whose phrase stands in the text as whole words. */
export function magicMatch<R extends MagicHit & { on: boolean }>(text: string, rows: readonly R[], effectsOn: readonly string[]): R | null {
  const t = norm(text); if (!t) return null;
  for (const r of rows) {
    if (!r.on || !effectsOn.includes(r.fx)) continue;
    const p = norm(r.phrase); if (!p) continue;
    for (let at = t.indexOf(p); at >= 0; at = t.indexOf(p, at + 1)) {
      const before = at > 0 ? t[at - 1] : ' ', after = at + p.length < t.length ? t[at + p.length] : ' ';
      if (!WORD.test(before) && !WORD.test(after)) return r;
    }
  }
  return null;
}
const magicked = new Set<string>();
/** true the first time for a message id (arrival, or the moment a hidden one is opened), never again. */
export function magicOnce(id: string): boolean { if (!id || magicked.has(id)) return false; magicked.add(id); if (magicked.size > 4000) magicked.delete(magicked.values().next().value as string); return true; }
const magicSubs = new Set<(h: MagicHit & { id: string }) => void>();
export function askMagic(h: MagicHit & { id: string }) { magicSubs.forEach(f => f(h)); }
export function onMagic(f: (h: MagicHit & { id: string }) => void): () => void { magicSubs.add(f); return () => { magicSubs.delete(f); }; }
