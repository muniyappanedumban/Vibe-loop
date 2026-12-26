/** Small rules of the ten new parts (owner 16 Dec; every switch OFF). Servers: more_chat.py, more_glow.py. No phone here: test/moreParts.test.ts. */
export type Listen = { on: boolean; now: number; i?: number; playing?: boolean; pos?: number; at?: number; joined?: boolean; items?: { id: string; title?: string; artist?: string | null; url?: string; durationSec?: number; coverUrl?: string | null; by?: string; gone?: boolean }[]; people?: { id: string; name: string }[] };
/** Where the song is now, in seconds. `skew`: the server's clock minus this phone's. */
export const songAt = (v: Listen, now: number, skew: number): number => Math.max(0, ((v.pos ?? 0) + (v.playing ? now + skew - (v.at ?? now) : 0)) / 1000);
/** Only a real difference is corrected: small jumps are heard, half a second isn't. */
export const outOfStep = (mine: number, theirs: number): boolean => Math.abs(mine - theirs) > 1.2;

export const HANDS_FREE = [10, 20, 30, 60, 120, 240] as const;
export const handsFreeChoices = (most: number): number[] => { const l = HANDS_FREE.filter(m => m <= most); return l.length ? l : [most]; };

export type Seen = { user: { id: string; name: string; handle?: string }; viewedAt?: number; at?: number; replied?: boolean; moji?: number | null };
export type SeenTab = 'all' | 'new' | 'replied';
/** Who saw it: by name or @ID, answered, or new since I last looked. */
export const findSeen = (list: Seen[], q: string, tab: SeenTab, looked: number): Seen[] => { const w = q.trim().replace(/^@/, '').toLowerCase();
  return list.filter(x => (tab === 'all' || (tab === 'replied' ? !!x.replied || !!x.moji : (x.viewedAt ?? x.at ?? 0) > looked)) && (!w || `${x.user.name} ${x.user.handle ?? ''}`.toLowerCase().includes(w))); };

export const sizeText = (b?: number | null): string => (!b ? '' : b >= 1073741824 ? `${(b / 1073741824).toFixed(1)} GB` : b >= 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`);
export const sumSize = (items: { id: string; attachment?: { size?: number } }[], picked: string[]): number => items.reduce((n, x) => n + (picked.includes(x.id) ? x.attachment?.size ?? 0 : 0), 0);

export type OpenedLink = { url: string; at: number };
const LINK_DAYS = 30 * 86_400_000, LINKS_MOST = 200;
export const readLinks = (raw: string | null, now: number): OpenedLink[] => { try { const l = JSON.parse(raw ?? '[]'); return Array.isArray(l) ? l.filter(x => typeof x?.url === 'string' && /^https?:/.test(x.url) && typeof x.at === 'number' && x.at > now - LINK_DAYS) : []; } catch { return []; } };
export const addLink = (l: OpenedLink[], url: string, now: number): OpenedLink[] => [{ url, at: now }, ...l.filter(x => x.url !== url)].slice(0, LINKS_MOST);

/** The choices of a new poll, and which of them is right when it is a quiz. */
export const quizBody = (options: string[], right: string | null, why: string): { right?: number; why?: string } => { const i = right === null ? -1 : options.indexOf(right); return i < 0 ? {} : { right: i, ...(why.trim() ? { why: why.trim().slice(0, 200) } : {}) }; };
export type QuizPoll = { quiz?: boolean; right?: number; why?: string; myVote: number | null };
/** Of one choice: right, the wrong one I took, or nothing to say. */
export const quizMark = (p: QuizPoll, i: number): 'right' | 'wrong' | null => (!p.quiz || p.right === undefined ? null : i === p.right ? 'right' : i === p.myVote ? 'wrong' : null);

/** UX lane 1 What's new (whatsNew, OFF): how many of the listed changes came after the newest one this person already saw. Pure. */
export const unseenCount = (items: readonly { at: number }[], seenAt: number): number => items.filter(x => typeof x.at === 'number' && x.at > (seenAt || 0)).length;
export const newestAt = (items: readonly { at: number }[]): number => items.reduce((m, x) => (typeof x.at === 'number' && x.at > m ? x.at : m), 0);
