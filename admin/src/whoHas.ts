/* UX 60: who has one switch, in plain lines (GET /admin/features/center/{key}/who). */
export type Who = {
  key: string; name: string; everyone: boolean; rule?: Record<string, unknown>;
  layers: { layer: string; kind: string; on: boolean }[];
  location: { text: string } | null; hold: { kind?: string; reason?: string } | null;
  rollout: { state?: string; pct?: number; states?: string[]; cities?: string[] } | null;
  people: { on: number; off: number }; lists: Record<string, Record<string, number>>;
  names?: { on: string[]; off: string[] };
};

const KIND: Record<string, string> = {
  country: 'Country', zone: 'Region', state: 'State', city: 'City', slab: 'Follower group', lang: 'Language', role: 'Role',
  device: 'Phone', appver: 'App version', plan: 'Plan', acct: 'Account kind', mode: 'Section', user: 'Person',
};
const SUBJECT: Record<string, string> = { user: 'people', account: 'accounts', creator: 'creators', employee: 'staff', advertiser: 'businesses', zone: 'states', group: 'groups' };

export const layerWord = (layer: string) => {
  const i = layer.indexOf(':'); const kind = i < 0 ? layer : layer.slice(0, i);
  return `${KIND[kind] ?? kind}: ${i < 0 ? '' : layer.slice(i + 1)}`;
};

/** One line per way the switch reaches people, most general first. */
export function whoLines(w: Who): string[] {
  const out = [`Everyone: ${w.everyone ? 'on' : 'off'}`];
  if (w.hold) out.push(`Stopped (${w.hold.kind ?? 'hold'}): nobody gets it while the stop stays`);
  const r = w.rule ?? {};
  if (r.enabled === false) out.push('Feature rule: closed for everyone');
  for (const [k, word] of [['regions', 'Only in'], ['notRegions', 'Not in'], ['cities', 'Only in cities'], ['notCities', 'Not in cities'], ['plans', 'Only on plans']] as const) {
    const v = r[k]; if (Array.isArray(v) && v.length) out.push(`${word}: ${v.join(', ')}`);
  }
  if (typeof r.minAge === 'number') out.push(`Age ${r.minAge} and over`);
  for (const l of w.layers) out.push(`${layerWord(l.layer)} → ${l.on ? 'on' : 'off'}`);
  if (w.location) out.push(`Place rules: ${w.location.text}`);
  if (w.rollout && typeof w.rollout.pct === 'number') {
    const where = [...(w.rollout.states ?? []), ...(w.rollout.cities ?? [])];
    out.push(`Rollout: ${w.rollout.pct}% of people (${w.rollout.state ?? 'draft'})${where.length ? ` in ${where.join(', ')}` : ''}`);
  }
  if (w.people.on || w.people.off) out.push(`Own setting: ${w.people.on} on, ${w.people.off} off`);
  for (const [subj, by] of Object.entries(w.lists)) {
    const allow = (by.free ?? 0) + (by.partial ?? 0); const deny = by.denied ?? 0;
    if (allow || deny) out.push(`Lists (${SUBJECT[subj] ?? subj}): ${allow} allowed, ${deny} blocked`);
  }
  return out;
}
