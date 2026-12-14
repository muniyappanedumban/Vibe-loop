// VibeMap places by name (server switches travelStreets, travelForYou, travelAsk, all OFF). Words only: the app never shows a position as numbers.
export type Found = { id: string; name: string; kind: string; what: string; where: string; lat: number; lng: number; hours?: string; open?: boolean | null; km?: number; pin?: string; why?: string };
export type ForYou = { ask: boolean; on: boolean; recent: Found[]; places: Found[] };
export type FindTab = 'all' | 'street' | 'area' | 'place';
export const TABS: FindTab[] = ['all', 'street', 'place', 'area'];
export const inTab = (f: Found, t: FindTab) => t === 'all' || (t === 'place' ? f.kind !== 'street' && f.kind !== 'area' : f.kind === t);
const away = (km?: number) => (km == null ? '' : km < 1 ? `${Math.max(100, Math.round(km * 10) * 100)} m` : km < 10 ? `${km.toFixed(1)} km` : `${Math.round(km)} km`);
/** Street · Gandhipuram, Coimbatore · 1.2 km */
export const foundLine = (f: Found) => [f.what, f.where, away(f.km)].filter(Boolean).join(' · ');
/** The typed start of a name, to be shown bold: [bold, rest]. */
export function hit(name: string, q: string): [string, string] { const n = q.trim().length; return n && name.toLowerCase().startsWith(q.trim().toLowerCase()) ? [name.slice(0, n), name.slice(n)] : ['', name]; }
/** "medical shop near Cross Cut Road" is a question, "Cross Cut Road" is a name. */
export const isAsk = (q: string) => /\S+\s+(near|close to|around|in|at)\s+\S{2,}/i.test(q.trim()) || /\bnear me\b/i.test(q);
export const searchUrl = (side: string, q: string, at?: { lat: number; lng: number } | null) => `/travel/search?side=${side}&q=${encodeURIComponent(q.trim().slice(0, 60))}${at ? `&lat=${at.lat.toFixed(3)}&lng=${at.lng.toFixed(3)}` : ''}`;
export const askUrl = (side: string, q: string, at?: { lat: number; lng: number } | null) => `/travel/ask?side=${side}&q=${encodeURIComponent(q.trim().slice(0, 200))}${at ? `&lat=${at.lat.toFixed(3)}&lng=${at.lng.toFixed(3)}` : ''}`;
/** A village or area only moves the map; a place or street also opens its card. */
export const hasCard = (f: Found) => !f.id.startsWith('pin:');
/** Where a place somebody wrote is asked; null for words that can't be a place (too short, a link, a meeting address). */
export const writtenUrl = (side: string, text?: string | null) => { const t = (text ?? '').trim(); return t.length < 3 || /https?:|www\.|@/i.test(t) || /^(online|remote|anywhere|phone|video)$/i.test(t) ? null : `/travel/written?side=${side}&text=${encodeURIComponent(t.slice(0, 300))}`; };
