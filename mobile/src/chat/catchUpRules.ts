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
