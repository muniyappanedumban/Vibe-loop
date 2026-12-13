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

const USED = 'vl.admin.used';
type Store = Pick<Storage, 'getItem' | 'setItem'>;
const read = (s: Store): Record<string, number> => { try { const v = JSON.parse(s.getItem(USED) || '{}'); return v && typeof v === 'object' && !Array.isArray(v) ? v : {}; } catch { return {}; } };
/** One more opening of a page, kept on this browser only. */
export function countOpen(slug: string, s: Store): void { if (!slug || slug === 'dashboard') return; try { const v = read(s); v[slug] = (Number(v[slug]) || 0) + 1; s.setItem(USED, JSON.stringify(v)); } catch { /* private mode: no list */ } }
/** The pages to show on top: the ones this person opens most, then the starter list, only pages they may open, no page twice. */
export function mostUsed(allowed: readonly string[], starter: readonly string[], s: Store, n = 8): string[] {
  const v = read(s); const ok = new Set(allowed);
  const mine = Object.keys(v).filter(k => ok.has(k) && Number(v[k]) > 0).sort((a, b) => Number(v[b]) - Number(v[a]) || a.localeCompare(b));
  return [...new Set([...mine, ...starter.filter(k => ok.has(k))])].slice(0, n);
}
/** The first pages a new owner needs; shown until their own use fills the list. */
export const STARTER = ['switchdesk', 'simpleplaces', 'users', 'moderation', 'approvals', 'payouts', 'adsdesk', 'supportdesk'] as const;
