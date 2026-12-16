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
