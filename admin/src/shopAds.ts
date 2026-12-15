// Small-shop ads (owner 14 Dec; contract v1 in .coord/ADS_TARGETING_14DEC.md, section 6). Plain helpers for the admin card: no React here.
export type Slot = { id: string; name: string; from: string; to: string; on: boolean; bps: number; dayBps?: Record<string, number> };
export type Shop = { app: boolean; web: boolean; minSlotMinutes: number; holdsPerDay: number; minPeople: number; versionViews: number; versionDays: number; looksFor?: LooksFor };

/** The ten switches, in the order the owner's steps ship (A to E). Each has the line an admin reads. */
export const SWITCHES: [key: string, name: string, line: string][] = [
  ['adsEasy', 'Easy ad', 'A shop makes an ad in four steps: what, where, who, how much and how long.'],
  ['adsHold', 'Hold and run again', 'A shop can hold its ad and run it again in one tap. Our team must give a reason to hold or stop one.'],
  ['adsSlots', 'Time slots', 'A shop chooses the days and times its ad runs. Outside them the ad waits and nothing is spent.'],
  ['adsSlotPrices', 'Price by time slot', 'Each time slot has its own price, set below. Works only while Time slots is on.'],
  ['adsAge', 'Choose by age', 'A shop can choose an age range, adults only. Job, house and loan ads can never use it.'],
  ['adsGender', 'Choose women or men', 'A shop can show an ad to women or to men. People are asked once and may choose not to say.'],
  ['adsDevice', 'Choose by device', 'A shop can choose phones, tablets or computers, and Android, iPhone or the website.'],
  ['adsReadLang', 'Languages people read', 'An ad in a language also reaches people who said they read that language.'],
  ['adsSmallZones', 'Small zones on the map', 'A shop can draw up to five small areas on the map for its ad.'],
  ['adsCircle', 'Change the circle on the map', 'A shop makes the circle of its ad smaller or wider with minus and plus or by pulling it, and sees how many people match.'],
  ['adsDayReports', 'What worked, with ideas', 'A business sees what worked by day, area, ad and group, with an idea for each. Groups under 20 people are never shown.'],
  ['adsFormatPage', 'Choose how the ad looks', 'A business chooses how its ad looks from one page with previews, showing only the ways that are switched on.'],
  ['adGroups', 'Ad groups inside a campaign', 'A campaign can have ad groups, each with its own place, people, hours and budget for a day, and the ads that belong to it.'],
  ['adsOffer', 'Make an offer', 'A business turns a photo and a price into a poster, then a post, a story or an ad.'],
  ['adsFestival', 'Festival planner', 'A business gets a ready plan of posts for Indian festivals. Only dates checked below are shown.'],
  ['adsReach', 'Reach and budget estimate', 'Before paying, a business sees about how many people may see its ad and the most it will pay. Hidden when there is too little data.'],
  ['adsVersions', 'Try two versions', 'Two approved ads of a campaign run side by side. The better one is named only when both have enough views.'],
  ['adsRajiFill', 'RAJI fills the ad form', 'A shop tells RAJI what it wants and RAJI fills the form. The shop still confirms.'],
];
export const LIMITS: [key: 'minSlotMinutes' | 'holdsPerDay' | 'minPeople' | 'versionViews' | 'versionDays', label: string, lo: number, hi: number][] = [
  ['minSlotMinutes', 'Shortest run in one time slot, in minutes', 15, 720], ['holdsPerDay', 'Most holds by one shop on one ad in a day', 1, 50],
  ['minPeople', 'Fewest people an ad with age or women/men may reach', 1000, 100000],
  ['versionViews', 'Two versions: views each one needs before a result', 200, 100000], ['versionDays', 'Two versions: longest test, in days', 2, 30]];
export const MAX_SLOTS = 12; export const DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'] as const;
const TIME = /^([01]\d|2[0-3]):[0-5]\d$/, ID = /^[a-z][a-z0-9_]{1,19}$/;

/** 10000 = the normal price. Shown to an admin as a percentage of the normal price. */
export const percentOf = (bps: number) => String(Math.round(bps) / 100);
export function bpsOf(text: string): number | null { const n = Number(text.trim()); return text.trim() && isFinite(n) && n >= 10 && n <= 1000 ? Math.round(n * 100) : null; }
/** "+20 %", "-20 %", "normal price". */
export function priceWords(bps: number): string { const d = Math.round(bps - 10000) / 100; return d === 0 ? 'normal price' : `${d > 0 ? '+' : '-'}${Math.abs(d)} %`; }
/** to before from = past midnight; it belongs to the day it starts. */
export function slotMinutes(s: Pick<Slot, 'from' | 'to'>): number { const m = (t: string) => +t.slice(0, 2) * 60 + +t.slice(3); const d = m(s.to) - m(s.from); return d > 0 ? d : d + 1440; }
/** The first thing wrong with the list, in plain words; null when it can be saved. */
export function slotsProblem(slots: Slot[], minMinutes: number): string | null {
  if (slots.length > MAX_SLOTS) return `At most ${MAX_SLOTS} time slots.`;
  const seen = new Set<string>();
  for (const s of slots) {
    const who = s.name.trim() || s.id || 'A slot';
    if (!ID.test(s.id)) return `${who}: the short name needs 2 to 20 small letters, digits or _ and starts with a letter.`;
    if (seen.has(s.id)) return `${who}: two slots have the same short name.`; seen.add(s.id);
    if (s.name.trim().length < 2 || s.name.length > 30) return `${who}: write a name of 2 to 30 letters.`;
    if (!TIME.test(s.from) || !TIME.test(s.to) || s.from === s.to) return `${who}: write both times like 17:00, and they can't be the same.`;
    if (slotMinutes(s) < minMinutes) return `${who}: shorter than the shortest run (${minMinutes} minutes).`;
    if (!(s.bps >= 1000 && s.bps <= 100000)) return `${who}: the price is from 10 to 1000 % of the normal price.`;
    for (const [d, v] of Object.entries(s.dayBps ?? {})) if (!(DAYS as readonly string[]).includes(d) || !(v >= 1000 && v <= 100000)) return `${who}: the price for ${d} is from 10 to 1000 %.`;
  }
  return null;
}

/** A different price on some days, typed as "sat 150, sun 150" (% of normal). Shown from, and read into, dayBps. Pure. */
export const daysText = (d?: Record<string, number>): string => DAYS.filter(k => d && d[k] != null).map(k => `${k} ${percentOf(d![k])}`).join(', ');
export function daysOf(text: string): Record<string, number> | null {
  const out: Record<string, number> = {};
  for (const part of text.split(',').map(x => x.trim().toLowerCase()).filter(Boolean)) {
    const m = /^([a-z]{3})\s+(\S+)$/.exec(part); const b = m ? bpsOf(m[2]) : null;
    if (!m || b === null || !(DAYS as readonly string[]).includes(m[1]) || m[1] in out) return null; out[m[1]] = b; }
  return out;
}

// ---------------- Places and ads: the circle's size, and which looks are for whom ----------------
export type LooksFor = Record<string, string[]>;
export const WHO: [key: string, label: string][] = [['professional', 'professional accounts'], ['organisation', 'organisations'], ['verified', 'verified accounts']];
export const LOOKS: [key: string, name: string][] = [['image', 'Picture'], ['video', 'Video'], ['carousel', 'Carousel'], ['blink', 'Story'], ['flick', 'Short video'], ['click_to_chat', 'Message me'], ['lead_form', 'Form'], ['collection_ad', 'Collection'], ['product_ad', 'One product'],
  ['service_ad', 'Service'], ['event', 'Event'], ['job_ad', 'Job'], ['group_invite', 'Group invite'], ['banner_ad', 'Banner'], ['audio', 'Sound'], ['text', 'Words only']];
export const PLACE_PARTS: [key: string, name: string, line: string][] = [['travelStreets', 'Exact streets and places', 'Search finds streets and shops, and shows the address in words, never numbers.'],
  ['travelForYou', 'Places for you', 'Suggestions from likes, saves and searches. Each person is asked once and can stop it. Never under 18, never from messages.'], ['travelAsk', 'Ask in your own words', 'RAJI and VibeMap understand “quiet cafe near Gandhipuram”.'],
  ['travelEverywhere', 'VibeMap where a place is written', 'A place on a post, shop, event, plan, job or Learn Route opens on VibeMap.']];
/** What is wrong with the two sizes as typed, with the server's own limits; null when they can be saved. */
export function circleProblem(min: string, max: string): string | null {
  const a = Number(min), b = Number(max); if (!min.trim() || !max.trim() || !isFinite(a) || !isFinite(b)) return 'Write both sizes as numbers.';
  return a < 0.5 ? 'The smallest circle is 0.5 km or more.' : b > 500 ? 'The widest circle is 500 km or less.' : a > b ? 'The smallest circle is bigger than the widest.' : null;
}
/** One tick turned over; a look with no tick is taken out, so it is open to every business. */
export function withWho(all: LooksFor, look: string, who: string): LooksFor { const now = all[look] ?? [], next = now.includes(who) ? now.filter(x => x !== who) : [...now, who], { [look]: _old, ...rest } = all; return next.length ? { ...rest, [look]: next } : rest; }

// Festival planner: a date counts only when a named person checked it and wrote where (GET/PUT/DELETE /admin/ads/festivals). The name is the one signed in, set by the server.
export type Fest = { date: string; name: string; kind: string; check: { states: string[]; by: string; at: number; source: string } | null };
export function festProblem(f: { date: string; name: string; source: string }, today: string): string | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(f.date) || f.date < today) return 'Choose a date from today on.'; if (f.name.trim().length < 2) return 'Write the name of the festival.';
  return f.source.trim().length < 4 ? 'Say where you checked the date, like the state holiday order.' : null;
}
export const festWhere = (states: string[], name: (c: string) => string) => states.length ? states.map(name).join(', ') : 'All of India';
