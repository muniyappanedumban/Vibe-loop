// Creator Studio 1.0: a project of many clips (features.studioProjects, OFF), as it is kept on the server (a Studio draft, body v 2; checked by
// backend/app/studio_project.py). Pure (tested): nothing here plays, sends or forgets anything; the original files are never changed.
export const FPS = 30, JOIN_SEC = 0.5, MIN = 0.2, STEPS = 60;
export type Look = { light: number; contrast: number; colour: number; temp: number; tint: number };
export type Join = 'none' | 'fade' | 'black' | 'slide' | 'wipe';
export type Clip = { id: string; url: string; name: string; kind: 'video' | 'photo' | 'still'; dur: number; start: number; end: number; speed: number; reverse: boolean; turn: 0 | 90 | 180 | 270; flip: boolean; steady: boolean;
  zoom: number; zoomTo: number | null; x: number; y: number; sound: number; fadeIn: number; fadeOut: number; clean: boolean; look: Look; join: Join; follow?: Follow | null };
/** One tap on a face or thing: the moment of the file, the place on the stage (ar: its width by height; all: the whole picture was shown). */
export type Follow = { at: number; x: number; y: number; ar: number; all: boolean };
export type Move = 'none' | 'pop' | 'rise' | 'type' | 'word';
export const FOLLOW_MOST = 300;
export type Item = { id: string; at: number; until: number; [k: string]: any };
export type TrackKind = 'captions' | 'music' | 'voice' | 'sfx' | 'broll' | 'overlay';
export type Track = { id: string; kind: TrackKind; hidden?: boolean; locked?: boolean; items: Item[] };
export type CapLook = { place: 'top' | 'middle' | 'bottom'; size: 'small' | 'medium' | 'big'; colour: string; mark: string | null; box: boolean; move?: Move };
export type File = { url: string; name: string; kind: 'video' | 'image' | 'audio'; dur: number };
export type Shape = '9:16' | '16:9' | '1:1' | '4:5';
export type Project = { v: 2; title: string; shape: Shape; fit: 'fill' | 'fit' | 'soft'; files: File[]; clips: Clip[]; tracks: Track[]; captions: CapLook; even: boolean; progress?: { colour: string; place: 'top' | 'bottom' } | null; cover?: { at?: number; url?: string } | null; /** its words are a festival's ready ones: which day, who greets, which language */ ready?: { fest: string; who: string; lang: string } | null };

export const LOOK: Look = { light: 0, contrast: 0, colour: 0, temp: 0, tint: 0 };
export const CAPS: CapLook = { place: 'bottom', size: 'medium', colour: '#FFFFFF', mark: null, box: true };
let n = 0; export const id = () => `${Date.now().toString(36)}${(n++).toString(36)}${Math.random().toString(36).slice(2, 5)}`;
const num = (v: unknown, lo: number, hi: number, d: number) => { const x = typeof v === 'number' ? v : NaN; return Number.isFinite(x) ? Math.max(lo, Math.min(hi, x)) : d; };
const r3 = (x: number) => Math.round(x * 1000) / 1000;
const FILE = /^\/media\/[A-Za-z0-9]{1,40}\.[a-z0-9]{1,5}$/;

export const blank = (title = ''): Project => ({ v: 2, title, shape: '9:16', fit: 'fill', files: [], clips: [], tracks: [], captions: CAPS, even: true });
export const clipOf = (f: File): Clip => ({ id: id(), url: f.url, name: f.name, kind: f.kind === 'image' ? 'photo' : 'video', dur: f.dur, start: 0, end: f.kind === 'image' ? 3 : Math.max(MIN, f.dur || 5), speed: 1, reverse: false, turn: 0, flip: false, steady: false,
  zoom: 1, zoomTo: null, x: 0.5, y: 0.5, sound: 1, fadeIn: 0, fadeOut: 0, clean: false, look: LOOK, join: 'none' });

/** A saved project opened again. What can't be read gets its ordinary value; a clip without a file is left out. A Join clips project opens too. */
export function open(b: any): Project {
  const clips = (Array.isArray(b?.clips) ? b.clips : []).filter((c: any) => FILE.test(c?.url)).map((c: any): Clip => {
    const start = num(c.start, 0, 7200, 0), dur = num(c.dur, 0, 7200, 0);
    return { id: typeof c.id === 'string' ? c.id : id(), url: c.url, name: String(c.name ?? ''), kind: ['photo', 'still'].includes(c.kind) ? c.kind : 'video', dur, start, end: Math.max(start + MIN, num(c.end, 0, 7200, dur || start + 3)),
      speed: num(c.speed ?? (b.v === 2 ? 1 : b.speed), 0.25, 4, 1), reverse: c.reverse === true, turn: [90, 180, 270].includes(c.turn) ? c.turn : 0, flip: c.flip === true, steady: c.steady === true, zoom: num(c.zoom, 1, 4, 1), zoomTo: typeof c.zoomTo === 'number' ? num(c.zoomTo, 1, 4, 1) : null,
      x: num(c.x, 0, 1, 0.5), y: num(c.y, 0, 1, 0.5), sound: num(c.sound ?? (b.v !== 2 && b.keepOrig === false ? 0 : 1), 0, 2, 1), fadeIn: num(c.fadeIn, 0, 5, 0), fadeOut: num(c.fadeOut, 0, 5, 0), clean: c.clean === true, look: { ...LOOK, ...(c.look ?? {}) }, join: ['fade', 'black', 'slide', 'wipe'].includes(c.join) ? c.join : 'none', ...(c.follow && typeof c.follow.x === 'number' && canFollow(c) ? { follow: { at: num(c.follow.at, 0, 7200, start), x: num(c.follow.x, 0, 1, 0.5), y: num(c.follow.y, 0, 1, 0.5), ar: num(c.follow.ar, 0.1, 10, 9 / 16), all: c.follow.all === true } } : {}) };
  });
  const tracks: Track[] = (b?.v === 2 && Array.isArray(b.tracks) ? b.tracks : []).filter((t: any) => t && Array.isArray(t.items)).map((t: any) => ({ ...t, items: t.items.filter((i: any) => i && i.until > i.at) }));
  const files = (Array.isArray(b?.files) ? b.files : []).filter((f: any) => FILE.test(f?.url)); const have = new Set(files.map((f: File) => f.url));
  for (const c of clips) if (!have.has(c.url)) { have.add(c.url); files.push({ url: c.url, name: c.name, kind: c.kind === 'photo' ? 'image' : 'video', dur: c.dur }); }
  return { v: 2, title: String(b?.title ?? ''), shape: ['16:9', '1:1', '4:5'].includes(b?.shape) ? b.shape : '9:16', fit: ['fit', 'soft'].includes(b?.fit) ? b.fit : 'fill', files, clips, tracks, captions: { ...CAPS, ...(b?.captions ?? {}) }, even: b?.even !== false,
    ...(b?.progress && /^#[0-9A-Fa-f]{6}$/.test(b.progress.colour) ? { progress: { colour: b.progress.colour, place: b.progress.place === 'top' ? 'top' : 'bottom' } } : {}), ...(typeof b?.cover?.at === 'number' ? { cover: { at: num(b.cover.at, 0, 7200, 0) } } : FILE.test(b?.cover?.url) ? { cover: { url: b.cover.url } } : {}), ...(typeof b?.ready?.fest === 'string' && typeof b.ready.who === 'string' && typeof b.ready.lang === 'string' ? { ready: { fest: b.ready.fest, who: b.ready.who, lang: b.ready.lang } } : {}) };
}
/** Only a video that stands as it was filmed, of up to five minutes, can follow. */
export const canFollow = (c: Pick<Clip, 'kind' | 'turn' | 'start' | 'end'>) => (c.kind ?? 'video') === 'video' && c.turn !== 90 && c.turn !== 270 && c.end - c.start <= FOLLOW_MOST;
/** How a caption stands a moment after it came: how many of its words are there, how big, how low and how clear. The same steps as the film's. */
export function arriving(move: Move | undefined, i: Item, t: number): { from: number; to: number; big: number; low: number; see: number } {
  const n = String(i.text).trim().split(/\s+/).length, still = { from: 0, to: n, big: 1, low: 0, see: 1 }, k = Math.floor((t - i.at) * FPS + 1e-6);
  if (move === 'pop') return k < 4 ? { ...still, big: [0.7, 0.9, 1.08, 1.04][Math.max(0, k)], see: k < 1 ? 0.5 : 1 } : still;
  if (move === 'rise') return k < 6 ? { ...still, low: (6 - k) / 6, see: (k + 1) / 7 } : still;
  if (move !== 'type' && move !== 'word') return still;
  const said = Array.isArray(i.words) && i.words.length === n ? i.words.map((w: any) => Number(w.at)) : null, step = move === 'type' ? Math.min(0.4, (i.until - i.at) / n) : (i.until - i.at) / n;
  let to = 1; while (to < n && t >= (said ? said[to] : i.at + to * step) - 1e-6) to++;
  return { ...still, from: move === 'word' ? to - 1 : 0, to };
}

/** A clip's time in the film, in whole pictures: the same sum as the server's. */
export const len = (c: Clip) => Math.max(1, Math.round((c.kind === 'video' ? (c.end - c.start) / c.speed : c.end - c.start) * FPS)) / FPS;
export const over = (a: Clip, b?: Clip) => (!b || a.join === 'none' ? 0 : Math.max(1, Math.round(Math.min(JOIN_SEC, len(a) / 3, len(b) / 3) * FPS)) / FPS);
export const starts = (cs: Clip[]) => { const out: number[] = []; let t = 0; cs.forEach((c, i) => { out.push(r3(t)); t += len(c) - over(c, cs[i + 1]); }); return out; };
export const total = (cs: Clip[]) => r3(cs.reduce((t, c, i) => t + len(c) - over(c, cs[i + 1]), 0));
/** Which clip stands at a moment of the film, and which moment of its file. */
export function at(cs: Clip[], t: number): { i: number; src: number } {
  const s = starts(cs); let i = 0; while (i + 1 < cs.length && t >= s[i + 1] - 1e-6) i++;
  const c = cs[i]; if (!c) return { i: -1, src: 0 };
  const d = Math.max(0, Math.min(len(c), t - s[i])); return { i, src: c.kind === 'still' ? c.start : c.kind === 'photo' ? d : r3(c.reverse ? c.end - d * c.speed : c.start + d * c.speed) };
}

/** Words, extra clips and texts stay with what they were put on when the film around them changes. Music and the voice run on by themselves. What lay
 *  only on a part that was taken out goes with it (undo brings both back). */
export function follow(was: Project, cs: Clip[]): Project {
  const s0 = starts(was.clips), s1 = starts(cs), end = total(cs);
  const find = (t: number): number | null => {
    const a = at(was.clips, t), c = was.clips[a.i]; if (!c) return null;
    for (let i = 0; i < cs.length; i++) { const x = cs[i]; if ((x as any).of !== undefined ? (x as any).of !== c.id && x.id !== c.id : x.id !== c.id) continue;
      if (x.kind !== 'video') return s1[i] + Math.min(len(x), t - s0[a.i]);
      if (a.src < x.start - 0.02 || a.src > x.end - 0.02) continue;
      return s1[i] + (x.reverse ? x.end - a.src : a.src - x.start) / x.speed; }
    return null;
  };
  const tracks = was.tracks.map(t => (t.kind === 'music' || t.kind === 'voice' ? t : { ...t, items: t.items.flatMap(i => {
    const a = find(i.at); if (a === null || a >= end - 0.05) return [];
    const by = a - i.at, until = Math.min(end, i.until + by); if (until - a < 0.1) return [];
    return [{ ...i, at: r3(a), until: r3(until), ...(Array.isArray(i.words) ? { words: i.words.map((w: any) => ({ ...w, at: r3(w.at + by) })) } : {}) }];
  }) }));
  return { ...was, clips: cs.map(c => { const { of: _of, ...x } = c as any; return x as Clip; }), tracks };
}

export const setClip = (p: Project, cid: string, v: Partial<Clip>): Project => follow(p, p.clips.map(c => (c.id === cid ? kept({ ...c, ...v }, c) : c)));
/** A mirrored picture has the tapped thing on its other side; a clip that can't follow lets it go. */
const kept = (c: Clip, was: Clip): Clip => (!c.follow ? c : !canFollow(c) ? { ...c, follow: null } : c.flip !== was.flip && c.follow === was.follow ? { ...c, follow: { ...c.follow, x: r3(1 - c.follow.x) } } : c);
export const addFiles = (p: Project, fs: File[], after?: string): Project => {
  const known = new Set(p.files.map(f => f.url)), new_ = fs.filter(f => f.kind !== 'audio').map(clipOf), k = after ? p.clips.findIndex(c => c.id === after) + 1 : p.clips.length;
  return { ...follow(p, [...p.clips.slice(0, k), ...new_, ...p.clips.slice(k)]), files: [...p.files, ...fs.filter(f => !known.has(f.url))] };
};
/** Cut in two at a moment of the film; too close to an end changes nothing. */
export function split(p: Project, t: number): Project {
  const a = at(p.clips, t), c = p.clips[a.i]; if (!c) return p; const d = t - starts(p.clips)[a.i]; if (d < MIN || len(c) - d < MIN) return p;
  const cut = c.kind === 'video' ? a.src : r3(c.kind === 'photo' ? d : c.start + d);
  const one = { ...c, ...(c.reverse ? { start: cut } : { end: cut }), join: 'none' as Join, fadeOut: 0 }, two: any = { ...c, id: id(), of: c.id, ...(c.reverse ? { end: cut } : { start: cut }), fadeIn: 0 };
  return follow(p, [...p.clips.slice(0, a.i), one, two, ...p.clips.slice(a.i + 1)]);
}
export const takeOut = (p: Project, cid: string): Project => follow(p, p.clips.filter(c => c.id !== cid));
export const copy = (p: Project, cid: string): Project => { const k = p.clips.findIndex(c => c.id === cid); if (k < 0) return p; return follow(p, [...p.clips.slice(0, k + 1), { ...p.clips[k], id: id() }, ...p.clips.slice(k + 1)]); };
export const reorder = (p: Project, from: number, to: number): Project => { if (from === to || !p.clips[from] || to < 0 || to >= p.clips.length) return p; const x = [...p.clips]; x.splice(to, 0, ...x.splice(from, 1)); return follow(p, x); };
/** The picture at this moment stands still for a while, then the clip goes on. */
export function hold(p: Project, t: number, sec = 1.5): Project {
  const a = at(p.clips, t), c = p.clips[a.i]; if (!c || c.kind !== 'video') return p;
  const q = split(p, t), still: Clip = { ...c, id: id(), kind: 'still', start: a.src, end: r3(a.src + sec), speed: 1, reverse: false, sound: 0, fadeIn: 0, fadeOut: 0, join: 'none' };
  return follow(q, [...q.clips.slice(0, a.i + (q === p && t <= starts(p.clips)[a.i] + MIN ? 0 : 1)), still, ...q.clips.slice(a.i + (q === p && t <= starts(p.clips)[a.i] + MIN ? 0 : 1))]);
}

export const items = (p: Project, k: TrackKind): Item[] => p.tracks.filter(t => t.kind === k).flatMap(t => t.items).sort((a, b) => a.at - b.at);
const put = (p: Project, k: TrackKind, f: (xs: Item[]) => Item[]): Project => {
  const t = p.tracks.find(x => x.kind === k); if (t?.locked) return p;
  return { ...p, tracks: t ? p.tracks.map(x => (x === t ? { ...t, items: f(t.items) } : x)) : [...p.tracks, { id: k, kind: k, items: f([]) }] };
};
export const addItem = (p: Project, k: TrackKind, i: Omit<Item, 'id'>): Project => put(p, k, xs => [...xs, { ...i, id: id() } as Item]);
export const setItem = (p: Project, k: TrackKind, iid: string, v: Partial<Item>): Project => put(p, k, xs => xs.map(i => { if (i.id !== iid) return i; const x = { ...i, ...v } as Item; if ('text' in v) delete x.words; return x.until > x.at ? x : i; }));      // changed words no longer match the times that were heard
export const dropItem = (p: Project, k: TrackKind, iid: string): Project => put(p, k, xs => xs.filter(i => i.id !== iid));
export const setTrack = (p: Project, k: TrackKind, v: Partial<Track>): Project => ({ ...p, tracks: p.tracks.map(t => (t.kind === k ? { ...t, ...v } : t)) });

// ---- subtitle files (SRT and WebVTT) ----
const stamp = (s: number, dot: string) => { const ms = Math.round(Math.max(0, s) * 1000); const z = (n: number, k = 2) => String(n).padStart(k, '0'); return `${z(Math.floor(ms / 3600000))}:${z(Math.floor(ms / 60000) % 60)}:${z(Math.floor(ms / 1000) % 60)}${dot}${z(ms % 1000, 3)}`; };
export const toSubs = (p: Project, kind: 'srt' | 'vtt'): string => (kind === 'vtt' ? 'WEBVTT\n\n' : '') + items(p, 'captions').map((x, i) => `${i + 1}\n${stamp(x.at, kind === 'vtt' ? '.' : ',')} --> ${stamp(x.until, kind === 'vtt' ? '.' : ',')}\n${String(x.text).split('-->').join('→')}${x.alt ? `\n${String(x.alt).split('-->').join('→')}` : ''}\n`).join('\n');
/** Words without style marks: taken away until none is left (one inside another too), then the three written signs once each, so "&amp;lt;" stays "&lt;". */
const SIGN: Record<string, string> = { amp: '&', lt: '<', gt: '>' };
const plain = (raw: string): string => { let s = raw.slice(0, 4000), was = ''; while (s !== was) { was = s; s = s.replace(/<[^<>]*>|\{\\[^{}]*\}/g, ''); } return s.replace(/&(amp|lt|gt);/g, (_, k: string) => SIGN[k]); };
/** A subtitle file as captions: only words and times are taken, never styles, pictures or anything else in it. Two lines stay one caption. */
export function fromSubs(text: string, end: number): { at: number; until: number; text: string }[] {
  const T = String.raw`(?:(\d{1,2}):)?(\d{1,2}):(\d{2})[.,](\d{1,3})`, line = new RegExp(`^\\s*${T}\\s*-->\\s*${T}`), sec = (m: RegExpMatchArray, k: number) => Number(m[k] ?? 0) * 3600 + Number(m[k + 1]) * 60 + Number(m[k + 2]) + Number(m[k + 3].padEnd(3, '0')) / 1000;
  const out: { at: number; until: number; text: string }[] = [];
  for (const part of text.slice(0, 2_000_000).replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n').split(/\n\s*\n/)) {
    const ls = part.split('\n'), k = ls.findIndex(l => line.test(l)); if (k < 0) continue; const m = ls[k].match(line)!;
    const at = sec(m, 1), until = Math.min(end, sec(m, 5)), words = plain(ls.slice(k + 1).join(' ')).replace(/\s+/g, ' ').trim().slice(0, 300);
    if (words && until - at >= 0.1) out.push({ at: r3(at), until: r3(until), text: words });
  }
  return out.sort((a, b) => a.at - b.at).slice(0, 600);
}

/** What the film still needs before it can be made; null: it is ready. */
export const missing = (p: Project): 'clips' | 'long' | null => (!p.clips.length ? 'clips' : total(p.clips) > 3600 ? 'long' : null);

export type Hist = { past: Project[]; now: Project; next: Project[]; tag?: string };
export const start = (p: Project): Hist => ({ past: [], now: p, next: [] });
/** tag: many small steps of one hand movement (a slider) are one step back. */
export const change = (h: Hist, now: Project, tag?: string): Hist => (now === h.now ? h : { past: tag && tag === h.tag ? h.past : [...h.past, h.now].slice(-STEPS), now, next: [], tag });
export const settle = (h: Hist): Hist => (h.tag ? { ...h, tag: undefined } : h);
export const undo = (h: Hist): Hist => (h.past.length ? { past: h.past.slice(0, -1), now: h.past[h.past.length - 1], next: [h.now, ...h.next] } : h);
export const redo = (h: Hist): Hist => (h.next.length ? { past: [...h.past, h.now], now: h.next[0], next: h.next.slice(1) } : h);
export const clock = (s: number) => `${Math.floor(Math.max(0, s) / 60)}:${String(Math.floor(Math.max(0, s) % 60)).padStart(2, '0')}`;
