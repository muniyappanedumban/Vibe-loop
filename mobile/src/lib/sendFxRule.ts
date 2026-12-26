// Send effects (owner 26 Dec, features.chatSendFx, OFF): the rules that decide when one plays. Pure, no React, tested.
// An effect plays once per message: (a) when the message arrives or is sent while the chat is open, decided by "it was not in the list when
// the chat opened", never by the clock (a phone's clock can be off); or (b) when the chat opens, on the NEWEST unread message from someone else
// that has one (the others stay still). Scrolling back, opening the chat again and drawing the list again never replay it (the prototype's old
// bug: every past effect replayed with each new message). Magic words follow the same rule.
const played = new Set<string>();       // played, or seen still: never again
const decided = new Map<string, boolean>();      // message id -> may play (once); ids never told here (a preview, the magic stage) may play
const lists = new Map<string, Set<string>>();     // open chat -> every id its list has held since it opened
function cap<T>(c: Set<T> | Map<T, unknown>, max: number) { while (c.size > max) c.delete(c.keys().next().value as T); }
const decide = (id: string, go: boolean) => { decided.delete(id); decided.set(id, go); cap(decided, 20000); };
/** The open chat's list as drawn now, oldest first. `first` is given only when the chat opens (the first unread id, fixed then, or null):
 *  then everything stays still except the newest unread message from someone else that `would` play. On later calls, what is new below a
 *  message already in the list came while the chat was open: of one batch only the newest that `would` play plays (a burst after a
 *  reconnect plays once); what is new above every known message is an older page and stays still. */
export function fxTrack<M extends { id: string; from?: string }>(chat: string, msgs: readonly M[], first: string | null | undefined, would: (m: M) => boolean): void {
  let known = lists.get(chat);
  if (first !== undefined || !known) {
    known = new Set(); lists.delete(chat); lists.set(chat, known); cap(lists, 12);
    const at = first ? msgs.findIndex(m => m.id === first) : -1; let pick: string | null = null;
    if (at >= 0) for (let k = msgs.length - 1; k >= at && !pick; k--) if (msgs[k].from !== 'me' && would(msgs[k])) pick = msgs[k].id;
    for (const m of msgs) { known.add(m.id); decide(m.id, m.id === pick); }
    return;
  }
  const lead = msgs.findIndex(m => known!.has(m.id)); let pick: string | null = null;
  for (let k = msgs.length - 1; k >= 0 && !pick; k--) if (!known.has(msgs[k].id) && (lead < 0 || k > lead) && would(msgs[k])) pick = msgs[k].id;
  for (const m of msgs) if (!known.has(m.id)) { known.add(m.id); decide(m.id, m.id === pick); }
}
/** The chat closed: its list is let go (what played or was seen still stays so). */
export const fxClose = (chat: string) => { lists.delete(chat); };
/** true once per message id, when the rule above lets it play; never again after the first look. */
export function fxShouldPlay(id: string): boolean {
  if (!id || played.has(id)) return false;
  const go = decided.get(id) !== false; played.add(id); cap(played, 4000);
  if (decided.has(id)) decide(id, false);      // still, also once it has left the played list
  return go;
}
/** For tests only. */
export const fxForget = () => { played.clear(); decided.clear(); lists.clear(); };

// "Play the effect again", from the message's long-press sheet: the bubble that holds it plays it once more.
const againSubs = new Set<(id: string) => void>();
export function replayFx(id: string) { againSubs.forEach(f => f(id)); }
export function onReplay(f: (id: string) => void): () => void { againSubs.add(f); return () => { againSubs.delete(f); }; }

// The hide group (foggy, scratch_ticket, two_thumbs, mirror_note, candle_read, ribbon_box): the words stay hidden until this person opens them
// on this phone, by the gesture, a single tap or the screen reader's activate. Not extra private: the message is stored like any other.
// Opened stays opened on this phone: the newest 500 ids are kept for the account (chat/fxOpenedStore reads them when a chat first opens).
export const OPENED_MAX = 500;
const opened = new Set<string>(); const openSubs = new Set<() => void>();
const told = () => openSubs.forEach(f => f());
const openedNow = new Set<string>();      // opened by the person in this run (a magic word inside plays then, never when the kept list is read back)
export const isOpened = (id: string): boolean => opened.has(id);
export const openedHere = (id: string): boolean => openedNow.has(id);
export function openHushed(id: string) { if (!id || opened.has(id)) return; opened.add(id); openedNow.add(id); cap(opened, OPENED_MAX); cap(openedNow, OPENED_MAX); told(); }
export function onOpened(f: () => void): () => void { openSubs.add(f); return () => { openSubs.delete(f); }; }
/** What the phone keeps: the newest 500, oldest first. */
export const openedIds = (): string[] => [...opened];
/** The ids read back from the phone go before anything opened since (those are newer). Anything that is not an id is left out. */
export function loadOpened(ids: readonly unknown[]) {
  const since = [...opened]; opened.clear();
  for (const x of ids) if (typeof x === 'string' && x && x.length <= 80) opened.add(x);
  for (const x of since) { opened.delete(x); opened.add(x); }
  cap(opened, OPENED_MAX); told();
}
/** Another account on this phone: nothing of the last one's stays in memory. */
export function forgetOpened() { openedNow.clear(); if (!opened.size) return; opened.clear(); told(); }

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
/** A sign that belongs to the letter before it: vowel signs, dots and joiners of the Indian scripts (each script is a block of 128 with its signs in the
 *  same places; Sinhala has its own), accents, the parts of an emoji. By number, because not every phone's engine knows \p{M}. */
const isSign = (c: number): boolean => {
  if (c === 0x200c || c === 0x200d || (c >= 0x300 && c <= 0x36f) || (c >= 0x20d0 && c <= 0x20ff) || (c >= 0xfe00 && c <= 0xfe0f) || (c >= 0x1f3fb && c <= 0x1f3ff) || (c >= 0xe0020 && c <= 0xe007f)) return true;
  if (c < 0x900 || c > 0xdff) return false;
  const o = c & 0x7f;
  if (c >= 0xd80) return o <= 3 || o === 0x4a || (o >= 0x4f && o <= 0x5f) || o === 0x72 || o === 0x73;
  return o <= 3 || (o >= 0x3a && o <= 0x3c) || (o >= 0x3e && o <= 0x4f) || (o >= 0x51 && o <= 0x57) || o === 0x62 || o === 0x63 || c === 0xa70 || c === 0xa71;
};
/** After the sign that takes the vowel away, the next consonant is drawn together with this one (Hindi "क्ष"); in Tamil only in க்ஷ and ஸ்ரீ. */
const joined = (last: number, c: number, sofar: string): boolean => {
  if (last === 0x200d) return true;
  if (c >= 0x1f1e6 && c <= 0x1f1ff) return last >= 0x1f1e6 && last <= 0x1f1ff && Array.from(sofar).length === 1;      // a flag is two letters
  if (last < 0x900 || last >= 0xd80 || (last & 0x7f) !== 0x4d || c < 0x900 || c >= 0xd80) return false;
  return last !== 0xbcd || (sofar === 'க்' && c === 0xbb7) || (sofar === 'ஸ்' && c === 0xbb0);
};
const ARABIC = /[\u0600-\u08ff\ufb50-\ufdff\ufe70-\ufeff]/;
/** The letters of a word as people see them, so an Indian letter never comes apart while it flies in. An Urdu word stays whole: its letters are written joined. */
export function lettersOf(w: string): string[] {
  if (ARABIC.test(w)) return [w];
  const out: string[] = []; let last = 0;
  for (const c of Array.from(w)) {
    const n = c.codePointAt(0)!, k = out.length - 1;
    if (k >= 0 && (isSign(n) || joined(last, n, out[k]))) out[k] += c; else out.push(c);
    last = n;
  }
  return out;
}
/** Words that are read from the right (Urdu) stand in that order while they play. */
export const fromRight = (s: string): boolean => ARABIC.test(s) || /[\u0590-\u05ff]/.test(s);
/** Lines of words of units. A token stays one unit; anything past the caps comes back as null (the bubble then plays without letters). */
export function fxWords(text: string, by: 'letter' | 'word'): FxUnit[][][] | null {
  const lines = (text ?? '').split('\n').map(l => l.split(/\s+/).filter(Boolean));
  const words = lines.flat(); if (!words.length || words.length > WORD_MAX) return null;
  const unit = (w: string): FxUnit[] => (by === 'word' ? [{ s: w, tok: TOK.test(w) }] : w.split(/(:(?:i_)?[a-z]+-[a-z]+-[a-z]+:)/).filter(Boolean).flatMap((p): FxUnit[] => (TOK.test(p) ? [{ s: p, tok: true }] : lettersOf(p).map(s => ({ s, tok: false })))));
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
