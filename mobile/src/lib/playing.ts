// The media player everywhere (owner, 15 Dec; backend media_player.py): the queue, the place kept in each video, the stop timer.
// Pure rules: no screen, no network, tested without React. /app-config → player is null while its switches are off: then today's player is used.
export type PlayerCfg = { everywhere: boolean; background: boolean; window: boolean; openWith: boolean; calls: boolean; next: boolean; raji: boolean; formats?: boolean; tv?: boolean; /** Videos: the buttons go while it plays */ clean?: boolean; /** Videos: two taps pause */ tapPause?: boolean; limits: { maxHeight: number; resumeDays: number; hideSec?: number } };
/** key: what the place is kept under. phone: a file on this phone, which never leaves it. */
export type Item = { key: string; uri: string; title: string; kind: 'video' | 'audio'; phone?: boolean; /** from a chat, a Mood or a story: never remembered, never on the lock screen, stops when the app is left */ hush?: boolean; /** the Drop it belongs to: "Save" follows that Drop's own rules */ post?: string };
/** A video that is on a page of the app. The key leaves out the signed part of the address, which changes. */
export const outside = (uri: string, title = '', hush = false, post?: string): Item => ({ key: uri.split('?')[0], uri, title: hush ? '' : title, kind: 'video', ...(hush ? { hush } : post ? { post } : null) });
/** A colour over the picture while watching. The video itself is not changed. */
export const TINTS = { warm: 'rgba(255,170,80,0.14)', cool: 'rgba(70,140,255,0.13)', rest: 'rgba(255,140,40,0.24)' } as const; export type TintKey = 'none' | keyof typeof TINTS;
export type Prefs = { clean: boolean; tapPause: boolean; background: boolean; window: boolean; calls: boolean; resume: boolean; next: boolean; autoNext: boolean; wifiHd: boolean; raji: boolean; tv: boolean };
export const PREFS: Prefs = { clean: true, tapPause: true, background: true, window: true, calls: false, resume: true, next: true, autoNext: false, wifiHd: true, raji: false, tv: true };
export const cleanPrefs = (v: any): Prefs => Object.fromEntries(Object.entries(PREFS).map(([k, d]) => [k, typeof v?.[k] === 'boolean' ? v[k] : d])) as Prefs;

export type Queue = { items: Item[]; at: number };
export const EMPTY: Queue = { items: [], at: -1 };
export const now = (q: Queue): Item | null => q.items[q.at] ?? null;
/** Plays `item`, inside `list` when it is one of it (next and previous then walk the list). */
export const start = (item: Item, list: Item[] = []): Queue => { const at = list.findIndex(x => x.key === item.key); return at < 0 ? { items: [item], at: 0 } : { items: list, at }; };
export const hasNext = (q: Queue) => q.at >= 0 && q.at < q.items.length - 1;
export const hasPrev = (q: Queue) => q.at > 0;
export const next = (q: Queue): Queue => hasNext(q) ? { ...q, at: q.at + 1 } : q;
/** Previous goes to the start first, as every player does: only within the first 3 seconds does it go one back. */
export const previous = (q: Queue, position: number): { q: Queue; restart: boolean } => position > 3 || !hasPrev(q) ? { q, restart: true } : { q: { ...q, at: q.at - 1 }, restart: false };

/** Where each video was left: {key: [seconds, length, when]}. */
export type Places = Record<string, [number, number, number]>;
export const MAX_PLACES = 100; const DAY = 86_400_000;
/** Kept after 10 seconds; forgotten near the end (the last 5 % or 30 seconds, whichever is shorter). */
export function keepPlace(p: Places, key: string, position: number, length: number, at: number, days: number): Places {
  const rest = Object.entries(p).filter(([k, v]) => k !== key && at - v[2] < days * DAY);
  const done = length > 0 && length - position <= Math.min(30, length * 0.05);
  const all = position >= 10 && !done ? [[key, [Math.floor(position), Math.floor(length), at]] as const, ...rest] : rest;
  return Object.fromEntries([...all].sort((a, b) => b[1][2] - a[1][2]).slice(0, MAX_PLACES)) as Places;
}
export const placeOf = (p: Places, key: string, at: number, days: number): number => p[key] && at - p[key][2] < days * DAY ? p[key][0] : 0;
export function cleanPlaces(v: any): Places {
  const ok = (x: any) => Array.isArray(x) && x.length === 3 && x.every(n => Number.isFinite(n) && n >= 0);
  return v && typeof v === 'object' && !Array.isArray(v) ? Object.fromEntries(Object.entries(v).filter(([, x]) => ok(x)).slice(0, MAX_PLACES)) as Places : {};
}

/** Stop timer: a time to stop at, or the end of this video. */
export type Stop = { at: number } | 'end' | null;
export const STOPS = [15, 30, 60, 90] as const;
export const due = (s: Stop, at: number) => !!s && s !== 'end' && at >= s.at;
export const minutesLeft = (s: Stop, at: number) => s && s !== 'end' ? Math.max(0, Math.ceil((s.at - at) / 60_000)) : 0;

/** The sizes on offer, inside the admin's highest; and 'auto' turned into a small one when the person keeps HD for Wi-Fi. */
export const sizes = (all: string[], maxHeight: number) => all.filter(x => !/\d/.test(x) || parseInt(x, 10) <= maxHeight);
export function sizeFor(picked: string, all: string[], c: { maxHeight: number; wifiHd: boolean; wifi: boolean; low: boolean }): string {
  const ok = sizes(all, c.maxHeight).sort((a, b) => parseInt(a, 10) - parseInt(b, 10));
  if (picked !== 'auto' && ok.includes(picked)) return picked;
  if (!ok.length) return 'auto';
  if (c.low || (c.wifiHd && !c.wifi)) return [...ok].reverse().find(x => parseInt(x, 10) <= 480) ?? ok[0];
  return ok.length < all.length ? ok[ok.length - 1] : 'auto';      // auto could pick a size above the admin's highest
}

/** How loud the video is beside a call: never over the people talking, unless the person chose it. */
/** Videos, for one person: what the admin allows and the person kept. Without the player both are off. */
export const videosFor = (c: PlayerCfg | null, p: Prefs) => ({ clean: c?.clean === true && p.clean, tapPause: c?.tapPause === true && p.tapPause, ms: Math.max(1, Math.min(10, c?.limits.hideSec ?? 2)) * 1000 });
export const CALL_LEVELS = [0.2, 0.4, 0.7, 1] as const;
export const levelOf = (volume: number, inCall: boolean, chosen: number | null) => Math.max(0, Math.min(1, inCall ? Math.min(volume, chosen ?? 0.4) : volume));

/** May it play now? During a LoopVib call only with the admin's part and the person's own choice. */
export const mayPlay = (c: PlayerCfg | null, p: Prefs, inCall: boolean) => !inCall || (!!c?.calls && p.calls);
/** A file another app handed over ("Open with LoopVib"), or null when the address is something else. */
export function fromOutside(url: string | null | undefined): Item | null {
  if (!url || !/^(content|file):\/\//i.test(url)) return null;
  let name = ''; try { name = decodeURIComponent(url.split(/[?#]/)[0]).split(/[/:]/).pop() ?? ''; } catch {}
  return { key: 'phone:' + url, uri: url, title: /^\d+$/.test(name) ? '' : titleOf(name), kind: isSound(name) ? 'audio' : 'video', phone: true };
}
export const isSound = (name: string, mime?: string | null) => mime ? mime.startsWith('audio/') : /\.(mp3|m4a|aac|wav|flac|ogg|opus)$/i.test(name);
export const titleOf = (name: string) => name.replace(/\.[a-z0-9]{2,4}$/i, '').replace(/_/g, ' ').trim().slice(0, 120);
/** RAJI's offer, after the person tapped yes: only known actions, only with the person's own switch. */
export const SAYS = ['settings', 'sound', 'save', 'mute', 'unmute', 'brighter', 'darker'] as const; export type Say = typeof SAYS[number];
export type Ask = { do: Say } | { do: 'resume' | 'pause' | 'next' } | { stopIn: number } | { tone: 'bass' | 'theatre' };
export function askOf(c: PlayerCfg | null, p: Prefs, v: any): Ask | null {
  if (!c?.raji || !p.raji) return null;
  if (['resume', 'pause', 'next'].includes(v?.do)) return { do: v.do };
  if (SAYS.includes(v?.do)) return { do: v.do };
  if (Number.isInteger(v?.stopIn) && v.stopIn >= 5 && v.stopIn <= 180) return { stopIn: v.stopIn };
  return v?.tone === 'bass' || v?.tone === 'theatre' ? { tone: v.tone } : null;
}
