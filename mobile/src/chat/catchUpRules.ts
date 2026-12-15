/** Curated #082 unread catch-up and #090 action inbox: plain word rules over messages already on this phone (test/hushCatchUp.test.ts).
 *  Nothing is sent, logged or stored except which rows the person marked done (ids only). It is word matching, not AI, and says so. */
import { hushUnreadChats } from '../lib/counts';
import { hasLock } from '../lib/encryptionWords';
import { shortWords } from './shortWords';
export type M = { id: string; from: string; kind: string; text: string; plain?: string; enc?: unknown; deleted?: boolean; pending?: boolean; at: number; expiresAt?: number | null; replyTo?: { id: string } | null };
export type C = { id: string; title: string; group: boolean; unread: number; locked: boolean; request: boolean; archived?: boolean; module?: string };
export type Why = 'mention' | 'ask' | 'when' | 'link';
/** The readable words of a text message, or null: media, deleted, disappeared and undecrypted messages are left out. */
export function words(m: M, now: number): string | null {
  if (m.kind !== 'text' || m.deleted || m.pending || (m.expiresAt && m.expiresAt <= now)) return null;
  const t = (m.enc ? m.plain : m.text)?.trim(); return t && (!m.enc || hasLock(m.enc, t)) && shortWords(t) === t ? t : null;   // cards and stickers have no words to show
}
const ASK = /\b(can|could|will|would) (you|u)\b|\b(please|pls|plz)\b|\bdon['’]?t forget\b|\bremind me\b|\b(send|call|text|tell|bring|get) me\b|\bneed you to\b|\b(bhej|bata|kar|la) ?(do|dena|dijiye)\b/i;
const WHEN = /\b(today|tonight|tomorrow|kal|aaj|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|\b\d{1,2}([:.]\d{2})? ?(am|pm)\b|\b\d{1,2}[-/]\d{1,2}([-/]\d{2,4})?\b/i;
export function why(t: string, handle: string): Why | null {
  const h = handle.replace(/^@/, '').toLowerCase();
  if (h && new RegExp(`@${h.replace(/[^a-z0-9_.]/g, '').replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?![a-z0-9_])`, 'i').test(t)) return 'mention';
  return ASK.test(t) ? 'ask' : WHEN.test(t) ? 'when' : /https?:\/\//i.test(t) ? 'link' : null;
}
/** Chats either feature may read, beside shown() (the vault): not locked, not a request, not archived, Hush only. */
export const readable = (c: C) => !c.locked && !c.request && !c.archived && c.module !== 'glow';
export type Line = { id: string; from: string; text: string; why: Why | null; at: number };
export type Brief = { id: string; title: string; unread: number; lines: Line[]; more: boolean };
/** People you blocked are left out of both lists (the chat room still shows their group messages). Per unread chat: up to 3 of the unread messages, the ones that matter first. `more` = some unread text isn't on this phone or isn't listed. */
export function brief(convs: C[], msgs: Record<string, M[] | undefined>, shown: (id: string) => boolean, handle: string, blocked: readonly string[], now: number): Brief[] {
  return convs.filter(c => shown(c.id) && readable(c) && hushUnreadChats([c], []) > 0).map(c => {
    const fresh = (msgs[c.id] ?? []).filter(m => m.from !== 'me' && m.kind !== 'system').sort((a, b) => a.at - b.at).slice(-c.unread);
    const all = fresh.flatMap(m => { const t = blocked.includes(m.from) ? null : words(m, now); return t ? [{ id: m.id, from: m.from, text: t, why: why(t, handle), at: m.at }] : []; });
    const rank = { mention: 0, ask: 1, when: 2, link: 3 } as const; const r = (l: Line) => (l.why ? rank[l.why] : 4);
    const lines = [...all].sort((a, b) => r(a) - r(b) || b.at - a.at).slice(0, 3).sort((a, b) => a.at - b.at);
    return { id: c.id, title: c.title, unread: c.unread, lines, more: c.unread > lines.length };
  }).sort((a, b) => Number(b.lines.some(l => l.why === 'mention')) - Number(a.lines.some(l => l.why === 'mention')) || (b.lines.at(-1)?.at ?? 0) - (a.lines.at(-1)?.at ?? 0));
}
export type Action = Line & { convId: string; title: string };
export const ACTION_DAYS = 14;
/** Messages from others that ask you for something, newest first; gone once you reply to that message or mark it done. */
export function actions(convs: C[], msgs: Record<string, M[] | undefined>, shown: (id: string) => boolean, handle: string, done: readonly string[], blocked: readonly string[], now: number): Action[] {
  const skip = new Set(done); const since = now - ACTION_DAYS * 86400_000; const out: Action[] = [];
  for (const c of convs) { if (!shown(c.id) || !readable(c)) continue; const list = msgs[c.id] ?? []; const replied = new Set(list.filter(m => m.from === 'me' && m.replyTo).map(m => m.replyTo!.id));
    for (const m of list) { if (m.from === 'me' || blocked.includes(m.from) || m.at < since || skip.has(m.id) || replied.has(m.id)) continue; const t = words(m, now); const w = t && why(t, handle);
      if (t && (w === 'ask' || w === 'mention')) out.push({ id: m.id, from: m.from, text: t, why: w, at: m.at, convId: c.id, title: c.title }); } }
  return out.sort((a, b) => b.at - a.at).slice(0, 50);
}
type F = Record<string, unknown> | null | undefined;
export const briefOffered = (features: F) => features?.unreadBrief === true; export const actionsOffered = (features: F) => features?.actionInbox === true;
/** One account's choices: both start off; `done` keeps the last 500 ids. */
/** digest: the hour of the daily reminder (curated 034); absent = off. */
export type Mine = { brief: boolean; actions: boolean; done: string[]; digest?: number };
export const DIGEST_HOURS = [9, 13, 20] as const;
export const NONE: Mine = { brief: false, actions: false, done: [] };
export const cleanMine = (v: any): Mine => ({ brief: v?.brief === true, actions: v?.actions === true, done: Array.isArray(v?.done) ? v.done.filter((x: unknown) => typeof x === 'string').slice(-500) : [], ...(DIGEST_HOURS.includes(v?.digest) ? { digest: v.digest } : {}) });
export const digestOffered = (features: F) => features?.importantDigest === true;
/** Is there an unread message that names you or asks you for something? Only this yes or no goes into the reminder. */
export const anyImportant = (b: readonly Brief[]): boolean => b.some(c => c.lines.some(l => l.why === 'mention' || l.why === 'ask'));
/** The next time it is `hour` o'clock on this phone. */
export function nextAt(hour: number, now: number): Date { const d = new Date(now); d.setHours(hour, 0, 0, 0); if (d.getTime() <= now) d.setDate(d.getDate() + 1); return d; }

// ---------------- Catch me up: the short version of one group's unread messages (rajiCatchUp, OFF; owner's yes 16 Dec) ----------------
// Made on this phone from messages that are already on it, so an encrypted group stays encrypted: nothing is sent. The lines are people's own words, sorted by
// plain rules; RAJI never rewrites or guesses what somebody meant.
const DECIDED = /\b(final|finalised|finalized|confirmed|decided|booked|fixed|let['’]?s (go|do|take|meet)|we(['’]?ll| will) (go|take|meet|do)|i(['’]?ll| will) (book|bring|pay|buy|come|do)|done deal|pakka|theek hai)\b/i;
const ASKS = /\?\s*$|^(who|what|when|where|which|shall|should|can|kaun|kya|kab|kaha|yaar|enna|eppo|enga)\b.*\?/i;
export type Short = { decided: Line[]; asked: Line[]; open: Line[]; read: number; missing: number };
export function shortVersion(list: M[], unread: number, handle: string, blocked: readonly string[], now: number): Short {
  const fresh = list.filter(m => m.from !== 'me' && m.kind !== 'system').sort((a, b) => a.at - b.at).slice(-Math.max(1, unread)); const answered = new Set(list.filter(m => m.replyTo).map(m => m.replyTo!.id));
  const all = fresh.flatMap(m => { const t = blocked.includes(m.from) ? null : words(m, now); return t ? [{ id: m.id, from: m.from, text: t, why: why(t, handle), at: m.at }] : []; });
  const used = new Set<string>(); const take = (f: (l: Line) => boolean, n: number) => { const r = all.filter(l => !used.has(l.id) && f(l)).slice(-n); r.forEach(l => used.add(l.id)); return r; };
  const asked = take(l => l.why === 'mention', 3); const open = take(l => ASKS.test(l.text) && !answered.has(l.id), 3); const decided = take(l => DECIDED.test(l.text), 4);
  return { decided, asked, open, read: all.length, missing: Math.max(0, unread - fresh.length) };
}
export type CatchCfg = { on?: boolean; perDay?: number; min?: number } | undefined;
export type Catch = { offer: boolean; keep: boolean; never: string[]; day: string; n: number; kept: { id: string; at: number; unread: number }[] };
export const NO_CATCH: Catch = { offer: true, keep: false, never: [], day: '', n: 0, kept: [] };
export const cleanCatch = (v: any): Catch => ({ offer: v?.offer !== false, keep: v?.keep === true, never: Array.isArray(v?.never) ? v.never.filter((x: unknown) => typeof x === 'string').slice(-200) : [], day: typeof v?.day === 'string' ? v.day : '', n: Number(v?.n) || 0,
  kept: Array.isArray(v?.kept) ? v.kept.filter((x: any) => typeof x?.id === 'string').slice(-10).map((x: any) => ({ id: x.id, at: Number(x.at) || 0, unread: Number(x.unread) || 0 })) : [] });
export const usesLeft = (c: Catch, cfg: CatchCfg, day: string): number => Math.max(0, (cfg?.perDay ?? 0) - (c.day === day ? c.n : 0));
/** May the button be shown in this chat? Never in a locked, hidden, requested or archived chat, nor where the person said no. */
export const catchOffered = (c: C | undefined, unread: number, shownHere: boolean, mine: Catch, cfg: CatchCfg, day: string): boolean =>
  !!c && cfg?.on === true && c.group && shownHere && readable(c) && mine.offer && !mine.never.includes(c.id) && unread >= (cfg.min ?? 30) && usesLeft(mine, cfg, day) > 0;
