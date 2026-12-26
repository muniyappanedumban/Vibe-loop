// People list: its filters and the address it asks. The plan column is the app's own plan; a phone is known only once the person allowed notifications.
export const PEOPLE_PAGE = 100;
export const PEOPLE_FILTERS: [string, string, [string, string][]][] = [
  ['status', 'Status', [['active', 'Active in 30 days'], ['quiet30', 'Not seen for 30 days'], ['never', 'Never signed in after joining'], ['suspended', 'Suspended'], ['reported', 'Reported, not decided yet'], ['closing', 'Closing (asked to delete)']]],
  ['kind', 'Kind', [['personal', 'Personal'], ['professional', 'Professional'], ['organisation', 'Organisation']]],
  ['phone', 'Phone', [['android', 'Android'], ['ios', 'iPhone'], ['none', 'Not known']]],
  ['paid', 'Plan', [['true', 'Paid'], ['false', 'Free']]],
  ['checked', 'Mobile number', [['true', 'Confirmed'], ['false', 'Not confirmed']]],
  ['verified', 'Verified badge', [['true', 'Verified'], ['false', 'Not verified']]],
  ['group', 'Group', [['creator:*', 'Creators'], ['business:*', 'Businesses']]],
  ['newest', 'Order', [['true', 'Newest first']]],
];
/** The filters that always show; the others wait behind More filters. State shows too. */
export const PEOPLE_FIRST = ['status', 'paid'];
export function peopleQuery(q: string, f: Record<string, string>, from: number): string {
  const p = new URLSearchParams({ more: 'true', limit: String(PEOPLE_PAGE), offset: String(from) });
  if (q.trim()) p.set('q', q.trim());
  for (const k of [...PEOPLE_FILTERS.map(x => x[0]), 'state']) if (f[k]) p.set(k, f[k]);
  return '/admin/users?' + p;
}
