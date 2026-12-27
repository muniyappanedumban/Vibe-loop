// Zones page: pure helpers, the same rules as the server's config_resolver.zone_for (test/zones.test.ts).
export type Zone = { name: string; countries: string[]; states?: string[]; districts?: string[]; pins?: string[]; level?: string; parent?: string; shapes?: import('./mapShapes').Shape[] };
export type Zones = [string, Zone][];
/** A simple map: [row, column] for each state, roughly where it lies. */
export const PLACE: Record<string, [number, number]> = {
  JK: [0, 2], LA: [0, 3], PB: [1, 2], CH: [1, 3], HP: [1, 4], HR: [2, 2], DL: [2, 3], UK: [2, 4], SK: [2, 7], AR: [2, 9], RJ: [3, 2], UP: [3, 3], BR: [3, 5], WB: [3, 6], AS: [3, 8], NL: [3, 9],
  GJ: [4, 1], MP: [4, 3], CG: [4, 4], JH: [4, 5], ML: [4, 7], TR: [4, 8], MN: [4, 9], DH: [5, 1], MH: [5, 2], TG: [5, 3], OD: [5, 5], MZ: [5, 9], GA: [6, 2], KA: [6, 3], AP: [6, 4], LD: [7, 2], KL: [7, 3], TN: [7, 4], PY: [7, 5], AN: [7, 7] };
const TWIN: Record<string, string> = { TS: 'TG', OR: 'OD' };      // one state, two codes
export const code = (s: string) => { const c = s.trim().toUpperCase(); return TWIN[c] ?? c; };
const india = (z: Zone) => !z.countries?.length || z.countries.includes('IN') || z.countries.includes('*');
const lists = (z: Zone, state: string) => (z.states ?? []).some(s => code(s) === state);

/** The zone a person in this state gets, when no district or PIN code zone fits them better. */
export function stateZone(zs: Zones, state: string): { key: string; listed: boolean } {
  const s = zs.find(([, z]) => lists(z, state) && india(z)); if (s) return { key: s[0], listed: true };
  const c = zs.find(([, z]) => z.countries?.includes('IN')) ?? zs.find(([, z]) => z.countries?.includes('*'));
  return { key: c?.[0] ?? 'GLOBAL', listed: false };
}
const tail = (d: string) => d.toLowerCase().split(':').pop()!;
const some = (xs: string[]) => xs.slice(0, 8).join(', ') + (xs.length > 8 ? ` and ${xs.length - 8} more` : '');

/** Many places at once into one zone: state codes, districts as TN:salem, PIN codes, with a comma, a space or a new line between. They leave every other zone.
 *  Nothing is saved here. `bad`: what could not be read, as it was written. */
export function movePlaces(zs: Zones, text: string, to: string): { zs: Zones; n: number; bad: string[] } {
  const st = new Set<string>(), ds = new Map<string, string>(), ps = new Set<string>(), bad: string[] = [];
  for (const w of text.split(/[,;\s]+/).filter(Boolean)) {
    const d = /^([A-Za-z]{2}):([A-Za-z0-9-]{1,80})$/.exec(w);
    if (/^[1-9]\d{5}$/.test(w)) ps.add(w); else if (d) ds.set(`${code(d[1])}:${d[2].toLowerCase()}`, `${d[1].toUpperCase()}:${d[2].toLowerCase()}`); else if (PLACE[code(w)]) st.add(code(w)); else bad.push(w);
  }
  const full = (x: string) => (x.includes(':') ? `${code(x.split(':')[0])}:${tail(x)}` : ''); const add = (old: string[] | undefined, more: string[]) => (more.length || old ? { v: [...(old ?? []), ...more] } : null);
  const next: Zones = zs.map(([k, z]) => { const out = { ...z };
    if (z.states) out.states = z.states.filter(s => !st.has(code(s))); if (z.districts) out.districts = z.districts.filter(x => !ds.has(full(x))); if (z.pins) out.pins = z.pins.filter(p => !ps.has(String(p)));
    if (k === to) { const a = add(out.states, [...st]), b = add(out.districts, [...ds.values()]), c = add(out.pins, [...ps]); if (a) out.states = a.v; if (b) out.districts = b.v; if (c) out.pins = c.v; }
    return [k, out]; });
  return { zs: next, n: st.size + ds.size + ps.size, bad };
}

/** What two zones both claim, and zones that reach nobody. The higher zone in the list wins. */
export function zoneWarnings(zs: Zones, names: Record<string, string> = {}): string[] {
  const out: string[] = [];
  for (let i = 0; i < zs.length; i++) for (let j = i + 1; j < zs.length; j++) {
    const [a, x] = zs[i], [b, y] = zs[j];
    const st = india(x) && india(y) ? Object.keys(PLACE).filter(s => lists(x, s) && lists(y, s)) : [];
    if (st.length) out.push(`${some(st.map(s => names[s] ?? s))}: in ${a} and ${b}. ${a} wins because it is higher.`);
    const full = (d: string) => (d.includes(':') ? `${code(d.split(':')[0])}:${tail(d)}` : '');
    const same = (p: string, q: string) => tail(p) === tail(q) && (!full(p) || !full(q) || full(p) === full(q));
    const ds = (x.districts ?? []).filter(d => (y.districts ?? []).some(e => same(d, e)));
    if (ds.length) out.push(`District ${some(ds)}: in ${a} and ${b}. ${a} wins because it is higher.`);
    const there = new Set((y.pins ?? []).map(String)); const ps = (x.pins ?? []).map(String).filter(p => there.has(p));
    if (ps.length) out.push(`PIN code ${some(ps)}: in ${a} and ${b}. ${a} wins because it is higher.`);
  }
  for (const [k, z] of zs) {
    if (!(z.countries?.length || z.states?.length || z.districts?.length || z.pins?.length)) out.push(`${k} covers nothing yet, so nobody is in it.`);
    else if (z.states?.length && !india(z)) out.push(`${k} lists states but not India, so its states don't count.`);
  }
  const rest = Object.keys(PLACE).filter(s => !stateZone(zs, s).listed);
  const to = rest.length ? zs.find(([k]) => k === stateZone(zs, rest[0]).key) : undefined;
  if (to?.[1].states?.length) out.push(`${some(rest.map(s => names[s] ?? s))}: in no zone, so they also get ${to[0]}, which covers all of India.`);
  return out;
}
