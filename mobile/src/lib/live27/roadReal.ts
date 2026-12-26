// Live engines: the chat, the trip and the ride. What the app has already, in the shape their pages read (g_road.js). Pure: tested in test/live27.road.test.ts.
export type Face = { name: string; hue: number; me?: boolean };
type Line = { id: string; from: string; kind: string; text?: string; plain?: string; enc?: unknown; deleted?: boolean; expiresAt?: number | null; sendAt?: number | null; sealedOnce?: boolean; failed?: string; automatic?: boolean };
type Room = { secretMode?: unknown; privateMode?: unknown; vanish?: unknown; fadeSec?: number | null; members?: { id: string; name: string; hue: number }[] };
/** A chat that is kept private, secret or that fades is not made into anything. */
export const mayLook = (c: Room): boolean => !c.secretMode && !c.privateMode && !c.vanish && !c.fadeSec;
/** The newest plain words of a chat: nothing that was taken back, that goes away, waits to be sent, or is seen once. */
export function plainLines(msgs: Line[], c: Room, me: Face, most: number): (Face & { text: string })[] {
  if (!mayLook(c)) return []; const who = new Map((c.members ?? []).map(m => [m.id, m]));
  return msgs.filter(m => m.kind === 'text' && !m.deleted && !m.expiresAt && !m.sendAt && !m.sealedOnce && !m.failed && !m.automatic).map(m => ({ m, text: String((m.enc ? m.plain : m.text) ?? '').replace(/\s+/g, ' ').trim() })).filter(x => x.text)
    .slice(-most).flatMap(({ m, text }) => { if (m.from === 'me') return [{ ...me, me: true, text }]; const p = who.get(m.from); return p ? [{ name: p.name, hue: p.hue ?? 215, text }] : []; });
}
/** The friends who are online for me now. `live` is what the live connection says; else the last time the server gave, as the friends page counts it. Nobody's time: nobody is guessed. */
export function onlineNow<F extends { id: string; name: string; hue?: number; lastSeen?: number | null }>(friends: F[], live: Record<string, { online: boolean }>, now: number): F[] {
  return friends.filter(f => f.lastSeen ? (live[f.id] ? live[f.id].online : now - f.lastSeen < 120_000) : false);
}
/** Minutes of the day (a day ends at 2 at night) as the clock says them. */
export const clockOf = (m: number): string => `${Math.floor((m % 1440) / 60)}:${String(m % 60).padStart(2, '0')}`;
/** "1080-1440" from the page: free hours in quarters of an hour, or null. */
export function hoursOf(v: unknown): { start: number; end: number } | null { const m = /^(\d{3,4})-(\d{3,4})$/.exec(String(v)); if (!m) return null; const start = +m[1], end = +m[2]; return start >= 960 && end <= 1560 && end - start >= 30 && start % 15 === 0 && end % 15 === 0 ? { start, end } : null; }
export type Step = { what: 'dinner' | 'film' | 'ride'; at: number };
/** "dinner:1140,film:1200" from the page: what fits into the common time. */
export function stepsOf(v: unknown): Step[] { return String(v).split(',').flatMap(x => { const m = /^(dinner|film|ride):(\d{3,4})$/.exec(x); return m && +m[2] >= 960 && +m[2] < 1560 ? [{ what: m[1] as Step['what'], at: +m[2] }] : []; }); }
/** The tasks of the plan with the evening's steps in front; steps that were put there before are replaced, everything else stays. */
export function withSteps(tasks: { id?: string; text: string }[], steps: Step[], word: (w: Step['what']) => string): { id?: string; text: string }[] {
  const names = (['dinner', 'film', 'ride'] as const).map(word), old = (t: string) => names.some(n => t.startsWith(n + ' ') && /^\d{1,2}:\d\d$/.test(t.slice(n.length + 1)));
  return [...steps.map(s => ({ text: `${word(s.what)} ${clockOf(s.at)}` })), ...tasks.filter(t => !old(t.text)).map(t => ({ id: t.id, text: t.text }))].slice(0, 30);
}
/** "0.412,0.633,1" from the page: where my finger is, 0 to 1. */
export function spotOf(v: unknown): { x: number; y: number; on: boolean } | null { const p = String(v).split(','); if (p.length !== 3) return null; const x = +p[0], y = +p[1]; return x >= 0 && x <= 1 && y >= 0 && y <= 1 ? { x, y, on: p[2] === '1' } : null; }

/* ---- the trip ---- */
type Spot = { name: string; lat: number; lng: number }; type TripIn = { title: string; starts?: string | null; days: { label: string; items: { title: string; place?: (Spot & { kind?: string }) | null }[] }[] };
/** The trips that have at least one stop with a public place from the list. A stop somebody only wrote has no point and is left out: nothing is guessed. */
export function globeOf(trips: TripIn[], day: (iso: string) => string): { title: string; when: string; stops: Spot[] }[] {
  return trips.map(t => ({ title: t.title, when: t.starts ? day(t.starts) : '', stops: t.days.flatMap(d => d.items).flatMap(i => i.place && Number.isFinite(i.place.lat) && Number.isFinite(i.place.lng) ? [{ name: i.place.name, lat: i.place.lat, lng: i.place.lng }] : []).filter((s, i, a) => !i || s.name !== a[i - 1].name).slice(0, 20) })).filter(t => t.stops.length);
}
const LAND: Record<string, 'sea' | 'hills' | 'city'> = { beach: 'sea', ferry_terminal: 'sea', viewpoint: 'hills', peak: 'hills', museum: 'city', gallery: 'city', mall: 'city', marketplace: 'city', station: 'city', metro: 'city' };
/** The days of a trip that have stops. The land only follows the kind of the first stop that says one. */
export function filmOf(t: TripIn, day: (iso: string) => string): { title: string; days: { label: string; date: string; stops: string[]; land: string }[] } | null {
  const days = t.days.map((d, i) => ({ label: d.label, date: t.starts ? day(new Date(Date.parse(t.starts + 'T00:00:00Z') + i * 86_400_000).toISOString().slice(0, 10)) : '', stops: d.items.map(x => x.title || x.place?.name || '').filter(Boolean).slice(0, 6), land: d.items.map(x => LAND[x.place?.kind ?? '']).find(Boolean) ?? '' })).filter(d => d.stops.length).slice(0, 14);
  return days.length ? { title: t.title, days } : null;
}
type Sun = (ms: number, lat: number, lng: number) => { up: number; dir: number };
const R0 = Math.PI / 180, turn = (d: number) => ((d + 180) % 360 + 360) % 360 - 180;
/** The way the front points when going straight from a to b, in degrees from north. */
export function heading(a: { lat: number; lng: number }, b: { lat: number; lng: number }): number { const d = (b.lng - a.lng) * R0, p = a.lat * R0, q = b.lat * R0; return (Math.atan2(Math.sin(d) * Math.cos(q), Math.cos(p) * Math.sin(q) - Math.sin(p) * Math.cos(q) * Math.cos(d)) / R0 + 360) % 360; }
/** Where the sun stands beside the window on a straight way: al = height, rl = degrees right of the front (below 0 = left), m = minute of the day in India. side: the window that gets the low sun for longer, '' = neither. */
export function seatOf(a: Spot, b: Spot, start: number, mins: number, sun: Sun): { from: string; to: string; side: 'left' | 'right' | ''; path: { al: number; rl: number; m: number }[] } | null {
  if (![a.lat, a.lng, b.lat, b.lng, start, mins].every(Number.isFinite) || mins < 10 || mins > 4320 || Math.abs(a.lat - b.lat) + Math.abs(a.lng - b.lng) < 0.05) return null; const n = 48, path: { al: number; rl: number; m: number }[] = []; let left = 0, right = 0;
  for (let i = 0; i <= n; i++) { const f = i / n, here = { lat: a.lat + (b.lat - a.lat) * f, lng: a.lng + (b.lng - a.lng) * f }, ms = start + mins * 60_000 * f, s = sun(ms, here.lat, here.lng), rl = turn(s.dir - (i < n ? heading(here, b) : heading(a, b))); path.push({ al: s.up, rl, m: Math.round(ms / 60_000 + 330) % 1440 });
    if (s.up > -1 && s.up < 14) { const g = Math.abs(Math.sin(rl * R0)); if (g > 0.3) { if (rl < 0) left += g; else right += g; } } }
  return { from: a.name, to: b.name, side: left + right < 0.5 || left === right ? '' : left > right ? 'left' : 'right', path };
}
/** Date (YYYY-MM-DD), "HH:MM" in India's time and hours ("5" or "5:30") as numbers; null while something is missing. */
export function wayTime(iso: string | null, at: string, long: string): { start: number; mins: number } | null {
  const t = /^([01]?\d|2[0-3]):([0-5]\d)$/.exec(at.trim()), l = /^(\d{1,2})(?:[:.]([0-5]\d))?$/.exec(long.trim()); if (!iso || !t || !l) return null;
  const start = Date.parse(`${iso}T${t[1].padStart(2, '0')}:${t[2]}:00+05:30`), mins = +l[1] * 60 + +(l[2] ?? 0); return Number.isFinite(start) && mins >= 10 && mins <= 4320 ? { start, mins } : null;
}
/** What to look for in the list of places for the strongest feeling. The list has beaches, sights and places to eat; it doesn't know snow or a party. */
export const FEEL: Record<string, string> = { sea: 'beach', snow: 'sights', hills: 'sights', night: 'restaurant' };
