// Where a chat brought from another chat app lives (features.waImport): files on this phone (the browser's own private store on the web), one folder for each account. Never sent to the server.
// Signing out takes them away: a shared phone must not keep them for the next person.
import { Platform } from 'react-native';
import { create } from 'zustand';
import { onForgetAccount, useSession } from '../lib/api';
import { onLeave, same, scope } from '../lib/accountScope';
import { BadZip, bytesOf, entries, utf8, type Entry, type Reader } from '../lib/unzip';
import { MOST_TEXT, parseChat, sortOf, textFile, titleOf, trueKind, type OldChat, type OldMsg } from '../lib/waImport';

export type OldMeta = { id: string; title: string; me: string | null; people: string[]; n: number; media: number; first: number; last: number; at: number };
export type Picked = { name: string; chat: OldChat; title: string; reader: Reader; files: Entry[]; mediaBytes: number; done: () => void };
const HOME = 'old-chats', ONE = 150_000_000, web = Platform.OS === 'web'; const acct = () => useSession.getState().activeId ?? '';
const fs = () => require('expo-file-system') as typeof import('expo-file-system');

// ---- the store: the same five things on a phone and in a browser ----
type Dir = { put: (name: string, b: Uint8Array | string) => Promise<void>; text: (name: string) => Promise<string | null>; url: (name: string) => Promise<string | null>; list: () => Promise<string[]>; drop: () => Promise<void>; free: () => number };
async function dir(path: string[], make = false): Promise<Dir | null> {
  if (web) {
    try {
      let d: any = await (navigator as any).storage.getDirectory(), up: any = d; for (const p of path) { up = d; d = await d.getDirectoryHandle(p, { create: make }); }
      const file = async (n: string) => { try { return await (await d.getFileHandle(n)).getFile() as File; } catch { return null; } };
      return { put: async (n, b) => { const w = await (await d.getFileHandle(n, { create: true })).createWritable(); await w.write(b); await w.close(); }, text: async n => (await file(n))?.text() ?? null,
        url: async n => { const f = await file(n); return f ? URL.createObjectURL(f) : null; }, list: async () => { const out: string[] = []; for await (const k of d.keys()) out.push(k); return out; },
        drop: () => up.removeEntry(path[path.length - 1], { recursive: true }), free: () => Infinity };
    } catch { return null; }
  }
  const { Directory, File, Paths } = fs(); const d = new Directory(Paths.document, ...path); if (!d.exists) { if (!make) return null; d.create({ intermediates: true, idempotent: true }); }
  return { put: async (n, b) => { const f = new File(d, n); if (f.exists) f.delete(); f.create(); f.write(b as any); }, text: async n => { const f = new File(d, n); return f.exists ? await f.text() : null; },
    url: async n => { const f = new File(d, n); return f.exists ? f.uri : null; }, list: async () => d.list().map(x => x.name), drop: async () => { d.delete(); }, free: () => Paths.availableDiskSpace ?? Infinity };
}

export const useOldChats = create<{ who: string; items: OldMeta[] | null }>(() => ({ who: '', items: null }));
export async function loadOld(): Promise<void> {
  const who = acct(), me = scope(); if (!who) return; const top = await dir([HOME, who]); const items: OldMeta[] = [];
  for (const id of top ? await top.list() : []) { try { const d = await dir([HOME, who, id]); const m = JSON.parse((await d?.text('meta.json')) ?? 'null'); if (m?.id === id) items.push(m); else await d?.drop(); } catch { /* one bad folder */ } }      // no meta: it was stopped half way
  if (same(me)) useOldChats.setState({ who, items: items.sort((a, b) => b.last - a.last) });
}
onLeave(() => useOldChats.setState({ who: '', items: null })); onForgetAccount(id => { dir([HOME, id]).then(d => d?.drop()).catch(() => {}); });

// ---- reading the file the person picked ----
async function readerOf(uri: string): Promise<{ r: Reader; done: () => void }> {
  if (web) { const b = await (await fetch(uri)).blob(); return { r: { size: b.size, read: async (at, n) => new Uint8Array(await b.slice(at, at + n).arrayBuffer()) }, done: () => {} }; }
  const { File, FileMode } = fs(); const f = new File(uri), h = f.open(FileMode.ReadOnly);
  return { r: { size: f.size ?? 0, read: async (at, n) => { h.offset = at; return await h.readBytes(n); } }, done: () => { try { h.close(); } catch {} if (/cache/i.test(uri)) try { f.delete(); } catch {} } };      // the copy the file picker made
}
/** 'big' | 'other': why a file can't be used. */
export class NotAChat extends Error {}
export async function openExport(uri: string, name: string, mostMb: number, media: boolean): Promise<Picked> {
  const { r, done } = await readerOf(uri);
  try {
    if (r.size > mostMb * 1_048_576) throw new NotAChat('big');
    let text = '', files: Entry[] = []; const magic = await r.read(0, 4);
    if (magic[0] === 0x50 && magic[1] === 0x4b) {
      const all = await entries(r), t = textFile(all.map(x => x.name)); if (!t) throw new NotAChat('other');
      text = utf8(await bytesOf(r, all.find(x => x.name === t)!, MOST_TEXT)); files = media ? all.filter(x => sortOf(x.name) && x.size > 0 && x.size <= ONE) : [];
    } else { if (r.size > MOST_TEXT) throw new NotAChat('big'); text = utf8(await r.read(0, r.size)); }
    const chat = parseChat(text); if (!chat.msgs.length || !chat.people.length) throw new NotAChat('other');
    const named = new Set(chat.msgs.map(m => m.file).filter(Boolean)); files = files.filter(x => named.has(x.name));      // only what a message shows
    return { name, chat, title: titleOf(name) || chat.people.slice(0, 2).join(', '), reader: r, files, mediaBytes: files.reduce((n, x) => n + x.size, 0), done };
  } catch (e) { done(); throw e instanceof BadZip ? new NotAChat('other') : e; }
}

// ---- keeping it ----
export async function keep(p: Picked, o: { me: string | null; pictures: boolean; voice: boolean }, step: (part: number) => void, stopped: () => boolean): Promise<string | null> {
  const who = acct(), mine = scope(), id = Date.now().toString(36) + Math.random().toString(36).slice(2, 6), path = [HOME, who, id];
  const want = p.files.filter(x => (sortOf(x.name) === 'voice' ? o.voice : o.pictures)), need = want.reduce((n, x) => n + x.size, 0); const d = (await dir(path, true))!; if (!d) throw new NotAChat('room');
  try {
    if (d.free() < need + 50_000_000) throw new NotAChat('room');
    const saved = new Map<string, string>(); let got = 0;
    for (const [i, x] of want.entries()) {
      if (stopped() || !same(mine)) { await d.drop(); return null; }
      const to = `f${i}.${/\.([a-z0-9]+)$/i.exec(x.name)![1].toLowerCase()}`;      // our own name, never the file's
      try { const b = await bytesOf(p.reader, x, ONE); if (trueKind(x.name, b)) { await d.put(to, b); saved.set(x.name, to); } } catch (e) { if (!(e instanceof BadZip)) throw e; }      // one broken photo doesn't stop the rest
      got += x.size; step(need ? got / need : 1); await new Promise(r => setTimeout(r, 0));
    }
    const msgs = p.chat.msgs.map(m => (m.file ? { ...m, file: saved.get(m.file) ?? '', text: saved.has(m.file) ? m.text : [m.file, m.text].filter(Boolean).join('\n') } : m));
    await d.put('msgs.json', JSON.stringify(msgs));
    if (stopped() || !same(mine)) { await d.drop(); return null; }
    await d.put('meta.json', JSON.stringify({ id, title: p.title, me: o.me, people: p.chat.people.slice(0, 1000), n: msgs.length, media: saved.size, first: p.chat.first, last: p.chat.last, at: Date.now() } satisfies OldMeta));      // last: without it the folder counts as unfinished
    await loadOld(); return id;
  } catch (e) { await d.drop().catch(() => {}); throw e; }
}
export async function openOld(id: string): Promise<OldMsg[] | null> { const t = await (await dir([HOME, acct(), id]))?.text('msgs.json'); return t ? JSON.parse(t) : null; }
export const oldFile = async (id: string, name: string): Promise<string | null> => (/^f\d+\.[a-z0-9]+$/.test(name) ? (await dir([HOME, acct(), id]))?.url(name) ?? null : null);
export async function dropOld(id: string): Promise<void> { await (await dir([HOME, acct(), id]))?.drop(); useOldChats.setState(s => ({ items: (s.items ?? []).filter(x => x.id !== id) })); }
