/* The year of festivals (backend app/festival_looks.py): what the page shows of it. Pure, so it can be tested. */
/** Who checked a day; `alone`: the owner did both checks. */
export type Sign = { by: string; by2?: string; alone?: boolean };
export type Clash = { key: string; id: string; name: string; date: string; with: { id: string; name: string; states: string[] }[]; to: '' | 'festival' | 'quiet'; by: string };
export type Fest = { id: string; name: string; kind: string; cls: string; colors: string[]; /** deep, middle, main, second, light: the five the whole theme is made of */ look: string[]; care: string; /** another name in one state */ local: Record<string, string>; /** another wording that was found, per language */ other: Record<string, string>; pat: number[]; states: string[]; fixed: string; months: number[]; span: [number, number]; fall: string; /** which drawing it has, 'none' for a day without one */ scene: string; icon: string; calm: boolean; districts: string[]; community: string; note: string; /** why its fixed day is not sure */ doubt: string; /** its day needs two different people */ two: boolean; /** who confirmed its fixed day */ sure?: Sign | null;
  greet: Record<string, string>; /** who looked at its colours, effect and icon; same: they are still what was seen */ seen?: { by: string; at: number; ok: boolean; same: boolean } | null; check: string[]; on: boolean; changed: boolean; days: { date: string; states: string[] }[]; use: Record<string, number>; problems: { what: string; fix: string; stop: boolean }[] };
export type Ask = { id: string; date: string; src: string; states: string[]; /** a second list that says the same */ also?: string[]; moon?: boolean; /** who checked it first: it waits for a second person */ half?: string; /** other days the lists name for the same place */ differ?: { date: string; src: string; states: string[] }[] };
export type Year = { year: number; stop: boolean; hand: { id: string; by: string } | null; pics: string; order: string[]; items: Fest[]; ask: Ask[]; dates: (Ask & Sign & { source: string })[]; half: (Ask & Sign & { source: string })[]; /** fixed days nobody doubts, and those that need two people, both still unconfirmed */ wait: string[]; doubted: string[]; clash: Clash[]; sources: Record<string, { name: string; url: string; official?: boolean }>; read: string; falls: string[]; langs: Record<string, string[]>; names: Record<string, string>; icons: string[];
  okay: Record<string, { by: string }>; texts: { who: string; lang: string; text: string; ok: boolean }[]; modes: Record<string, number>; past: { v: number; at: number; by: string; what: string }[] };
export const KIND: Record<string, string> = { festival: 'Festival', national: 'National day', state: 'State day', remembrance: 'Remembrance', observance: 'Observance', day: 'Bank or office day' };
export const CLASS: Record<string, string> = { public: 'Public holiday', optional: 'Optional holiday', bank: 'Bank holiday', cultural: 'Cultural', observance: 'Observance', education: 'Schools' };
export const USED: Record<string, string> = { card: 'cards opened', words: 'words sent', icon: 'icons used', poster: 'posters made', sticker: 'stickers made', hidden: 'times hidden' };
export const MODE: Record<string, string> = { region: 'their state', india: 'all India only', one: 'one festival', still: 'no falling shapes', original: 'always the original look' };
export const LANG: Record<string, string> = { en: 'English', hi: 'Hindi', ta: 'Tamil', te: 'Telugu', kn: 'Kannada', ml: 'Malayalam', mr: 'Marathi', bn: 'Bengali', gu: 'Gujarati', pa: 'Punjabi', or: 'Odia', as: 'Assamese', ur: 'Urdu', ne: 'Nepali', kok: 'Konkani', mai: 'Maithili', lus: 'Mizo', mni: 'Manipuri', ks: 'Kashmiri', bo: 'Tibetan', bho: 'Bhojpuri', doi: 'Dogri', sd: 'Sindhi' };
export type More = { near: { key: string; name: string; date: string; why: 'none' | 'one' | 'clash' | 'look' }[]; told: { date?: string; sent?: number; done?: boolean }; plans: { k: string; id: string; startAt: number; endAt: number; states: string[]; langs: string[]; newDays: number; by: string; by2?: string; alone?: boolean; /** both checks it needs are there */ ready: boolean; /** somebody looked at its look as it is now */ looked?: boolean }[];
  local: (Sign & { k: string; name: string; date: string; state: string; districts: string[]; source: string })[] };
export const NEAR: Record<string, string> = { none: 'nobody has checked it', one: 'one person checked it, a second is needed', clash: 'a quiet day and a festival meet, please decide', look: 'nobody has looked at this look as it is now' };
/** What stands in a date-and-time field is India time, wherever this computer is. */
export const istInput = (v: string) => Date.parse(`${v}:00+05:30`);
export const onIst = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' });
/** The names under a day. */
export const signed = (s: Sign) => (s.alone ? `${s.by} (the owner, both checks)` : s.by2 ? `${s.by} and ${s.by2}` : s.by);
/** The festivals one state sees: its own and those of all India. '' = every one. */
export const inState = (f: Fest, st: string) => !st || !f.states.length || f.states.includes(st);
/** Which app icon it brings, said plainly: its own, one it shares, or none that fits. */
export function iconSays(f: Fest, items: Fest[]): string {
  if (f.calm) return 'A quiet day: the phone keeps LoopVib\'s usual icon.'; if (!f.icon) return 'No icon of ours fits it: the phone keeps LoopVib\'s usual icon.';
  const o = items.filter(x => x.id !== f.id && x.icon === f.icon).map(x => x.name); return o.length ? `It shares the icon ${f.icon} with ${o.slice(0, 3).join(', ')}${o.length > 3 ? ` and ${o.length - 3} more` : ''}.` : `It has its own icon, ${f.icon}.`;
}
/** Has a named person looked at it as it is now and found it fine? Only then can it be worn or planned. */
export const looked = (f?: Fest) => !!f?.seen && f.seen.ok && f.seen.same;
export const seenSays = (f: Fest) => (!f.seen ? 'Nobody has looked at it yet.' : !f.seen.same ? `${f.seen.by} looked at it, but it was changed since. Look again.` : f.seen.ok ? `${f.seen.by} looked at it and found it fine.` : `${f.seen.by} said it has to be mended.`);
export type Closed = { read: string; rbi: string; open: string; none: string[]; lists: { state: string; name: string; source: { name: string; url: string; note?: string }; by: string; at: number; rows: { date: string; name: string; bank: boolean; office: boolean; moon?: boolean; part?: string }[] }[] };
export type Line = { f: Fest; date: string; sure: boolean };
/** One month: the sure days first by date, then the ones that still wait for a day in that month. */
export function month(y: Year, m: number, st: string): Line[] {
  const key = `${y.year}-${String(m).padStart(2, '0')}`, here = y.items.filter(f => inState(f, st)), sure: Line[] = [], wait: Line[] = [];
  for (const f of here) { const at = f.days.filter(d => d.date.startsWith(key) && (!st || !d.states.length || d.states.includes(st))); for (const date of new Set(at.map(d => d.date))) sure.push({ f, date, sure: true });
    if (!at.length && !f.days.length && f.fixed) { if (f.fixed.startsWith(key.slice(5))) wait.push({ f, date: `${y.year}-${f.fixed}`, sure: false }); } else if (!at.length && !f.days.length) { const a = y.ask.filter(x => x.id === f.id && x.date.startsWith(key) && (!st || !x.states.length || x.states.includes(st))); if (a.length) wait.push({ f, date: a[0].date, sure: false }); else if (f.months.includes(m) && !y.ask.some(x => x.id === f.id && x.date.startsWith(String(y.year)))) wait.push({ f, date: '', sure: false }); } }
  const by = (a: Line, b: Line) => (a.date || '9').localeCompare(b.date || '9') || a.f.name.localeCompare(b.f.name); return [...sure.sort(by), ...wait.sort(by)];
}
/** The suggestions grouped by where they were read, the official lists first. */
export function bySource(y: Year): { src: string; rows: Ask[] }[] { const g = new Map<string, Ask[]>(); for (const a of y.ask) g.set(a.src, [...(g.get(a.src) ?? []), a]); return [...g].map(([src, rows]) => ({ src, rows })).sort((a, b) => Number(!!y.sources[b.src]?.official) - Number(!!y.sources[a.src]?.official) || b.rows.length - a.rows.length); }
/** Greetings of one language that nobody has approved yet: a speaker reads the list once, then all of them go in one step. */
export const waiting = (y: Year, lang: string): Fest[] => y.items.filter(f => !f.calm && lang !== 'en' && f.greet[lang] && !y.okay[`${f.id}|${lang}`]);
/** Days the lists agree on: only these can be confirmed in one go. */
export const agreed = (rows: Ask[]) => rows.filter(a => !a.differ?.length);
/** One step up in the order staff set; the list grows by the festivals they name only. */
export const up = (order: string[], id: string) => { const i = order.indexOf(id); if (i < 0) return [...order, id]; if (!i) return order; const n = [...order]; [n[i - 1], n[i]] = [n[i], n[i - 1]]; return n; };
