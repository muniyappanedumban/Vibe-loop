/* Enterprise branch map (owner 13 Dec; switch entBranchMap, off): the maths. Branches come from GET /ent/branches; the map is the Ads
   website's own (mapMath, the admin's map background). No green: a status is told by a blue-to-violet colour AND a shape AND its word. */
import { toXY, viewFor, W, H, type View } from './mapMath.ts';

export type Branch = { id: string; code?: string; name: string; brandId?: string; brand?: string; zone?: string; city?: string; state?: string; pincode?: string;
  lat?: number | null; lng?: number | null; radiusM?: number | null; status?: string };
export type Pin = { x: number; y: number; items: Branch[] };

/** How a status is drawn. A status this list doesn't know is drawn as "other", never hidden. */
export const STATUS: Record<string, { label: string; color: string; shape: 'dot' | 'ring' | 'square' | 'cross' }> = {
  on: { label: 'Open', color: '#2F6BFF', shape: 'dot' },
  paused: { label: 'Paused', color: '#7C5CFF', shape: 'ring' },
  draft: { label: 'Not started', color: '#46557F', shape: 'square' },
  closed: { label: 'Closed', color: '#C80013', shape: 'cross' },
  other: { label: 'Other', color: '#46557F', shape: 'ring' },
};
export const statusOf = (b: Branch) => STATUS[b.status ?? ''] ?? STATUS.other;
export const placed = (b: Branch): b is Branch & { lat: number; lng: number } => typeof b.lat === 'number' && typeof b.lng === 'number' && Math.abs(b.lat) <= 90 && Math.abs(b.lng) <= 180;

/** The brands and zones that can be chosen, from the branches themselves (sorted, no blanks). */
export const choices = (items: Branch[]) => ({ brands: [...new Set(items.map(b => b.brand).filter(Boolean) as string[])].sort(), zones: [...new Set(items.map(b => b.zone).filter(Boolean) as string[])].sort() });
export const filtered = (items: Branch[], f: { brand?: string; zone?: string; status?: string }) =>
  items.filter(b => (!f.brand || b.brand === f.brand) && (!f.zone || b.zone === f.zone) && (!f.status || (b.status ?? '') === f.status));

/** Branches that fall close together on the screen become one group, so a zoomed-out map stays readable. Same input, same groups. */
export function grouped(items: Branch[], v: View, cell = 44): Pin[] {
  const by = new Map<string, Pin>();
  for (const b of [...items].filter(placed).sort((a, c) => a.id.localeCompare(c.id))) {
    const [x, y] = toXY(v, b.lat, b.lng); if (x < -cell || x > W + cell || y < -cell || y > H + cell) continue;
    const k = `${Math.floor(x / cell)}:${Math.floor(y / cell)}`; const p = by.get(k);
    if (p) { p.x = (p.x * p.items.length + x) / (p.items.length + 1); p.y = (p.y * p.items.length + y) / (p.items.length + 1); p.items.push(b); } else by.set(k, { x, y, items: [b] });
  }
  return [...by.values()];
}
/** A view that holds every placed branch, with room around; none placed = all of India. */
export function viewOfAll(items: Branch[], india: View): View {
  const p = items.filter(placed); if (!p.length) return india;
  const la = p.map(b => b.lat), ln = p.map(b => b.lng); const dLat = Math.max(...la) - Math.min(...la), dLng = Math.max(...ln) - Math.min(...ln);
  const v = viewFor((Math.max(...la) + Math.min(...la)) / 2, (Math.max(...ln) + Math.min(...ln)) / 2, 1);
  return { ...v, span: Math.min(33, Math.max(0.08, Math.max(dLat, dLng * H / W) * 1.4)) };
}
/** The service radius in km, only when it is a sensible size (50 m to 200 km); otherwise no circle is drawn. */
export const radiusKm = (b: Branch) => (typeof b.radiusM === 'number' && b.radiusM >= 50 && b.radiusM <= 200_000 ? b.radiusM / 1000 : null);
