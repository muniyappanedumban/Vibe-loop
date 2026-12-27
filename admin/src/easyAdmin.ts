/** Easy admin (owner, 13 Dec: the panel is complicated). Pure rules for: a switch shown by its plain name with one line on what people
 *  notice, and the pages this person opens most, on top. Names and lines come from the server's own feature list (/admin/features/center)
 *  and the panel's switch descriptions; a switch with neither is shown by its key in words, and says that no description is written yet. */
export type About = { id: string; name?: string | null; purpose?: string | null; place?: string | null };
export type SwitchWords = { name: string; notice: string; place: string; described: boolean };

/** "glow.storyViewers" → "Story viewers (Glow)". Only a fallback: it adds no meaning the key does not have. */
export function keyWords(key: string): string {
  const parts = key.split('.'); const last = parts[parts.length - 1].replace(/([a-z0-9])([A-Z])/g, '$1 $2').replace(/[_-]+/g, ' ').toLowerCase();
  const side = parts.length > 1 && (parts.includes('glow') ? 'Glow' : parts.includes('hush') ? 'Hush' : '');
  return last.charAt(0).toUpperCase() + last.slice(1) + (side ? ` (${side})` : '');
}
export function switchWords(key: string, about: About | undefined, desc: string | undefined): SwitchWords {
  const named = about?.name && about.name !== key ? about.name : ''; const purpose = (about?.purpose ?? '').trim();
  const name = named || desc || keyWords(key); const line = purpose || (named && desc && desc !== named ? desc : '');
  return { name, notice: line ? (/[.!?]$/.test(line) ? line : line + '.') : '', place: about?.place ?? '', described: !!line };
}
/** Every word of the search must be in the name, the line, the place or the key. */
export function switchMatches(q: string, key: string, w: SwitchWords, module = ''): boolean {
  const hay = `${w.name} ${w.notice} ${w.place} ${key} ${module}`.toLowerCase();
  return q.toLowerCase().split(/\s+/).filter(Boolean).every(t => hay.includes(t));
}
/** How well a switch answers a search: 0 the name starts with it, 1 a word of the name starts with it, 2 a word of the line or place starts with it,
 *  3 it is only inside a word (story in "history") or in the key. Lower comes first, so "story" lists Story switches before "Edited history". */
export function switchRank(q: string, w: SwitchWords): number {
  const terms = q.toLowerCase().split(/\s+/).filter(Boolean); if (!terms.length) return 0;
  const name = w.name.toLowerCase(); const rest = `${w.notice} ${w.place}`.toLowerCase();
  const starts = (text: string, t: string) => text.split(/[^a-z0-9]+/).some(x => x.startsWith(t));
  return Math.max(...terms.map(t => name.startsWith(t) ? 0 : starts(name, t) ? 1 : starts(rest, t) ? 2 : 3));
}
/** The matches of a search, best first, then by name. */
export function switchFind<R extends { key: string; module?: string }>(rows: R[], q: string, words: (k: string) => SwitchWords): R[] {
  return rows.filter(r => switchMatches(q, r.key, words(r.key), r.module ?? '')).map(r => ({ r, n: switchRank(q, words(r.key)), name: words(r.key).name }))
    .sort((a, b) => a.n - b.n || a.name.localeCompare(b.name)).map(x => x.r);
}
/** Plain words for the four ways a switch can be set. */
export const MODE_WORDS: Record<string, string> = { on: 'On', off: 'Off for everyone', read_only: 'Look only: people see it but cannot change anything', maintenance: 'Closed for repair: people see a notice' };
/** The line under a switch in the list: what is true now. */
export function stateLine(i: { switchOn: boolean; mode?: string; hold?: { kind: string } | null; essential?: boolean; locked?: boolean } | undefined): string {
  if (!i) return '';
  if (i.essential) return 'Always on: it protects people, so it cannot be turned off here.';
  if (i.hold) return `Stopped for a ${i.hold.kind} reason until someone releases it.`;
  if (i.locked) return i.switchOn ? 'Saved as On, but a server lock keeps it off for everyone. It opens when the lock is removed.' : 'Off';
  if (i.switchOn && i.mode && i.mode !== 'on') return MODE_WORDS[i.mode] ?? 'Limited';
  return i.switchOn ? 'On' : 'Off';
}

const USED = 'vl.admin.used';
type Store = Pick<Storage, 'getItem' | 'setItem'>;
const read = (s: Store): Record<string, number> => { try { const v = JSON.parse(s.getItem(USED) || '{}'); return v && typeof v === 'object' && !Array.isArray(v) ? v : {}; } catch { return {}; } };
/** One more opening of a page, kept on this browser only. */
export function countOpen(slug: string, s: Store): void { if (!slug || slug === 'dashboard') return; try { const v = new Map(Object.entries(read(s))); v.set(slug, (Number(v.get(slug)) || 0) + 1); s.setItem(USED, JSON.stringify(Object.fromEntries(v))); } catch { /* private mode: no list */ } }
/** The pages to show on top: the ones this person opens most, then the starter list, only pages they may open, no page twice. */
export function mostUsed(allowed: readonly string[], starter: readonly string[], s: Store, n = 8): string[] {
  const v = read(s); const ok = new Set(allowed);
  const mine = Object.keys(v).filter(k => ok.has(k) && Number(v[k]) > 0).sort((a, b) => Number(v[b]) - Number(v[a]) || a.localeCompare(b));
  return [...new Set([...mine, ...starter.filter(k => ok.has(k))])].slice(0, n);
}
/** The first pages a new owner needs; shown until their own use fills the list. */
export const STARTER = ['switchdesk', 'simpleplaces', 'users', 'moderation', 'approvals', 'payouts', 'adsdesk', 'supportdesk'] as const;

/** The groups of the Switch desk (owner, 15 Dec: one long list is hard to use). Every switch is in exactly one. */
export const SWITCH_GROUPS = [['all', 'All'], ['glow', 'Glow'], ['hush', 'Hush'], ['raji', 'RAJI'], ['business', 'Business'], ['website', 'Websites'], ['map', 'VibeMap'], ['links', 'Links'], ['shared', 'Whole app']] as const;
/** Everything in 3D, avatars and moving effects, whatever part of the app it is in. */
export const is3d = (key: string, name: string): boolean => /3d|avatar|effectsEngine/i.test(key) || /\b3D\b|avatar/i.test(name);
export type SwitchGroup = (typeof SWITCH_GROUPS)[number][0];
export function switchGroup(key: string, place?: string | null): Exclude<SwitchGroup, 'all'> {
  const k = key.split('.').pop() ?? key;
  if (/^(rji|raji)/.test(k)) return 'raji';
  if (/^(biz|business|shop|ads?([A-Z]|$)|enterprise|ent[A-Z]|leads?([A-Z]|$)|hiring|store[A-Z]|onetap|oneTap|marketplace|campaign)/.test(k)) return 'business';
  if (/^(landing|site[A-Z]|sites?$|web[A-Z]|publicSite)/.test(k)) return 'website';      // vl9 22 Dec: smaller groups, owner "keep it simple"
  if (/^(map[A-Z]|travel|vibeMap|cityMap|peopleMarks|speedAlert|monsoon)/.test(k)) return 'map';
  if (/^(link[A-Z]|links?$|readLater|shortLinks|deadLinks)/.test(k)) return 'links';
  const p = (place ?? '').toLowerCase();
  if (p.startsWith('glow') || key.startsWith('glow.')) return 'glow';
  if (p.startsWith('hush') || key.startsWith('hush.') || /^(chat|call|mood)[A-Z]/.test(k)) return 'hush';
  return 'shared';
}
