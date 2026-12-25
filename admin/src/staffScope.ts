// R136 item 6 + EM-19: one staff member's admin access limits. Pure; test/staffScope.test.ts. The server enforces the same (staff_security).
/** Each limit is true, false or null; null means "as today" (an unset limit never takes a right away). */
export type Tri = boolean | null;
export type Scope = { modules: string[]; zones: string[]; brands?: string[]; campaignIds: string[]; readOnly: Tri; draftOnly: Tri; canApprove: Tri;
  moneyVisible: Tri; export: Tri; endsAt: number | null; enforced?: boolean };
export const EMPTY: Scope = { modules: [], zones: [], campaignIds: [], readOnly: null, draftOnly: null, canApprove: null, moneyVisible: null, export: null, endsAt: null };

const list = (s: string) => [...new Set(s.split(/[\s,]+/).map(x => x.trim()).filter(Boolean))];

/** The PUT body, or why not. Read-only and draft-only can never approve (the server drops it too). */
export function scopeBody(s: Scope, zonesText: string, campaignsText: string, reason: string, now: number): { body?: object; problem?: string } {
  if (reason.trim().length < 3) return { problem: 'Write why (3 characters or more); it goes in the audit log' };
  if (s.modules.some(m => m !== 'hush' && m !== 'glow')) return { problem: 'Modules: Hush and/or Glow' };
  const zones = list(zonesText).map(z => z.toUpperCase());
  if (zones.some(z => z.length > 12)) return { problem: 'Zone codes are short, e.g. TN, KA' };
  const campaignIds = list(campaignsText);
  if (campaignIds.length > 200) return { problem: 'At most 200 campaigns' };
  if (s.endsAt !== null && s.endsAt <= now) return { problem: 'The end date must be in the future' };
  return { body: { modules: s.modules, zones, ...(s.brands ? { brands: s.brands } : {}), campaignIds, readOnly: s.readOnly, draftOnly: s.draftOnly, canApprove: s.readOnly === true || s.draftOnly === true ? false : s.canApprove,
    moneyVisible: s.moneyVisible, export: s.export, endsAt: s.endsAt, reason: reason.trim() } };
}

/** UX 48: what one person may do in the admin (GET /admin/staff/{id}/can-do), and with ?role= what a new role would give and take. */
export type CanDo = { userId: string; handle: string; role: string; perms: string[]; granular: boolean; areas: Record<string, string>;
  ifRole?: { role: string; perms: string[]; gain: string[]; lose: string[] } };
const VERB: Record<string, string> = { read: 'look', write: 'change', delete: 'delete', approve: 'approve', export: 'download files', limited: 'only the actions listed' };
const areaName = (a: string, areas: Record<string, string>) => (areas[a] ?? a).split(':')[0].trim();
/** Rights grouped by area, in plain words: [{ area: 'users', label: 'Members', can: ['look', 'change'] }]. */
export function byArea(perms: string[], areas: Record<string, string>): { area: string; label: string; can: string[] }[] {
  const m = new Map<string, string[]>();
  for (const p of perms) { const [a, v = ''] = p.split('.'); if (!m.has(a)) m.set(a, []); m.get(a)!.push(VERB[v] ?? v.replace(/_/g, ' ')); }
  return [...m].map(([area, can]) => ({ area, label: areaName(area, areas), can })).sort((x, y) => x.label.localeCompare(y.label));
}
/** The lines shown before a role is changed: what the person gains and loses. */
export function roleChangeLines(gain: string[], lose: string[], areas: Record<string, string>): string {
  const line = (ps: string[]) => byArea(ps, areas).map(g => `${g.label} (${g.can.join(', ')})`).join('; ');
  if (!gain.length && !lose.length) return 'What they may do stays the same.';
  return [gain.length ? `They gain: ${line(gain)}.` : '', lose.length ? `They lose: ${line(lose)}.` : ''].filter(Boolean).join('\n');
}
