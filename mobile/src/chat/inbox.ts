// LoopVib simple version (owner, 13 Dec): one chat engine, two inboxes. A chat belongs to the side it was started on (server: convs.module).
// Pure: no React, no network (test/inbox.test.ts). The one place that decides which inbox a chat is in.
import { hushUnread } from '../lib/counts';

export type Side = 'hush' | 'glow';
export type InboxConv = { id: string; title: string; module?: string; group?: boolean; archived?: boolean; request?: boolean; pinned?: boolean; muted?: boolean; folder?: string | null; unread: number;
  members?: readonly { name?: string; handle?: string }[]; last?: { at: number } | null };

/** Anything not marked as Glow is a Hush chat, so a missing or unknown mark can never show a Hush chat in Glow. */
export const sideOf = (c: { module?: string }): Side => (c.module === 'glow' ? 'glow' : 'hush');
/** glowOn = Glow has its own messages (admin). With it off, Glow has no inbox and Hush lists every chat, so none is lost. */
export const inInbox = (c: { module?: string }, side: Side, glowOn: boolean): boolean => (side === 'glow' ? glowOn && sideOf(c) === 'glow' : !glowOn || sideOf(c) === 'hush');

export type Filter = 'all' | 'unread' | 'groups' | 'pinned' | 'muted' | (string & {});
export type Pick = { side: Side; glowOn: boolean; shown: (id: string) => boolean; marked: readonly string[]; filter: Filter; q: string; view: 'chats' | 'requests' | 'archived' };

const isNew = (c: InboxConv, marked: readonly string[]) => c.unread > 0 || marked.includes(c.id);      // which rows to show, never a number (numbers: lib/counts.ts)
const has = (c: InboxConv, q: string) => !q || [c.title, ...(c.members ?? []).flatMap(m => [m.name, m.handle])].some(x => !!x && x.toLowerCase().includes(q));
/** The rows of one inbox: pinned first, then the newest. A search looks at every chat of this inbox, archived ones too, but never at requests. */
export function rowsOf<C extends InboxConv>(convs: readonly C[], o: Pick): C[] {
  const q = o.q.trim().toLowerCase();
  return convs.filter(c => inInbox(c, o.side, o.glowOn) && o.shown(c.id))
    .filter(c => (o.view === 'requests' ? !!c.request && !c.archived : !c.request && (o.view === 'archived' ? !!c.archived : !!q || !c.archived)))
    .filter(c => o.view !== 'chats' || o.filter === 'all' || (o.filter === 'unread' ? isNew(c, o.marked) : o.filter === 'groups' ? !!c.group : o.filter === 'pinned' ? !!c.pinned : o.filter === 'muted' ? !!c.muted : c.folder === o.filter))
    .filter(c => has(c, q))
    .sort((a, b) => Number(!!b.pinned) - Number(!!a.pinned) || (b.last?.at ?? 0) - (a.last?.at ?? 0));
}
/** The number on an inbox's button or tab: unread messages, not counting muted, archived, hidden chats and requests. `vault` null = not read yet: 0. */
export const unreadOf = (convs: readonly InboxConv[], side: Side, glowOn: boolean, vault: readonly string[] | null): number =>
  hushUnread(convs, vault, c => inInbox(c, side, glowOn));
/** Moods, one line per person: the newest first, your own apart. */
/** One row for each person: their Moods from old to new, how many I have not opened, and the one a tap opens (the first new one). New people first, then by time. */
export type MoodRow<S> = { id: string; all: S[]; fresh: number; open: S; last: S };
export function moodRows<S extends { by: string | { id: string }; at: number; seen?: boolean }>(list: readonly S[], me: string | null | undefined): MoodRow<S>[] {
  const by = new Map<string, S[]>(); for (const s of list) { if (typeof s.by === 'string' || s.by.id === me) continue; const l = by.get(s.by.id); if (l) l.push(s); else by.set(s.by.id, [s]); }
  return [...by].map(([id, l]) => { const all = l.sort((a, b) => a.at - b.at); return { id, all, fresh: all.filter(s => !s.seen).length, open: all.find(s => !s.seen) ?? all[0], last: all[all.length - 1] }; })
    .sort((a, b) => Number(b.fresh > 0) - Number(a.fresh > 0) || b.last.at - a.last.at);
}
/** Opened on this phone: "account:mood" and when that Mood ends. */
export type Opened = Record<string, number>;
export const stillOpen = (ids: Opened, now: number): Opened => Object.fromEntries(Object.entries(ids).filter(([, until]) => until > now));
/** The list as this phone knows it: seen when the server says so, or when this account opened it here. */
export const withOpened = <S extends { id: string; seen?: boolean }>(list: readonly S[], ids: Opened, me: string | null | undefined): S[] => list.map(s => (!s.seen && me && ids[`${me}:${s.id}`] ? { ...s, seen: true } : s));
export function moodPeople<S extends { by: string | { id: string }; at: number }>(list: readonly S[], me: string | null | undefined): { mine: S[]; others: S[] } {
  const own = (s: S) => typeof s.by === 'string' || s.by.id === me; const seen = new Set<string>(); const others: S[] = [];
  for (const s of [...list].sort((a, b) => b.at - a.at)) { if (own(s)) continue; const id = (s.by as { id: string }).id; if (!seen.has(id)) { seen.add(id); others.push(s); } }
  return { mine: list.filter(own).sort((a, b) => b.at - a.at), others };
}
