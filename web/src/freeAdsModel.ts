// Free ads, gifts and the extra words of an ad (owner 26 Dec; ads_free.py, ads_words.py, ads_links.py, ads_taglines.py, ads_help.py). Pure parts, tested in test/freeAds.test.ts.
// GET /ads/allowed says what this account may do right now; nothing here decides it. An older server (404) leaves every page as it was.
export type FreeRules = { open: boolean; ok: boolean; why: string; leftThisMonth: number | null; days: number; viewsADay: number | null; running: number; renewals: number; formats: string[]; places: string[]; states: string[]; review: boolean };
export type Gift = { id: string; days: number; viewsADay: number; places: string[]; until: number; note?: string | null };
export type Allowed = { accountName: string; free: FreeRules; paid: { ok: boolean; why: string; draft: boolean }; gifts: Gift[]; links: string[]; linkNames?: Record<string, string>; linkCheck?: boolean;
  tagline: boolean; taglines?: boolean; access?: boolean; moreButtons?: string[]; help?: boolean; versionDates?: boolean };
export type Say = { key: string; label: string; reason?: string; by?: string; from?: number };
export type FreeOf = { viewsADay: number | null; days: number | null; gift: boolean; renewalsLeft: number };
export type CaptionLine = { at: number; until: number; text: string };
export type LangWords = { title?: string; body?: string; tagline?: string; offer?: string; cta?: string };
export type Words = { tagline?: string; offer?: string; brand?: string; hashtags?: string[]; /** the terms of the offer */ terms?: string; alt?: string; captions?: CaptionLine[]; langs?: Record<string, LangWords> };
/** The words as they stand in the form: hashtags and captions are typed as text. */
export type WordsForm = { tagline: string; offer: string; brand: string; hashtags: string; terms: string; alt: string; captions: string; langs: { code: string; title: string; body: string; tagline: string; offer: string }[] };
export const NO_WORDS: WordsForm = { tagline: '', offer: '', brand: '', hashtags: '', terms: '', alt: '', captions: '', langs: [] };
/** English names only: this site is in English; the ad itself may be in any of them. */
export const LANGUAGES: [string, string][] = [['en', 'English'], ['ta', 'Tamil'], ['hi', 'Hindi'], ['te', 'Telugu'], ['kn', 'Kannada'], ['ml', 'Malayalam'], ['mr', 'Marathi'], ['bn', 'Bengali'], ['gu', 'Gujarati'], ['pa', 'Punjabi'], ['or', 'Odia'], ['as', 'Assamese'], ['ur', 'Urdu']];
const DAY = 86_400_000;

const clock = (s: number) => { const r = Math.round((s % 60) * 10) / 10; return `${Math.floor(s / 60)}:${r < 10 ? '0' : ''}${r}`; };
export const captionsText = (cs?: CaptionLine[]) => (cs ?? []).map(c => `${clock(c.at)}-${clock(c.until)} ${c.text}`).join('\n');
const secs = (t: string) => { const p = t.split(':').map(Number); return p.some(n => !Number.isFinite(n)) ? NaN : p.length === 2 ? p[0] * 60 + p[1] : p[0]; };
/** One line of captions: "0:00-0:03 Fresh tea all day". The first wrong line is named. */
export function readCaptions(text: string): { rows: CaptionLine[]; problem: string | null } {
  const rows: CaptionLine[] = []; let n = 0;
  for (const l of text.split('\n')) {
    n += 1; const s = l.trim(); if (!s) continue;
    const m = /^([\d:.]+)\s*(?:-|–|to)\s*([\d:.]+)\s+(.+)$/.exec(s); const at = m ? secs(m[1]) : NaN, until = m ? secs(m[2]) : NaN;
    if (!m || !(at >= 0) || !(until <= 60)) return { rows: [], problem: `Line ${n} of the captions: write the time and the words, like 0:00-0:03 Fresh tea all day (at most 60 seconds)` };
    if (until <= at) return { rows: [], problem: `Line ${n} of the captions ends before it starts` };
    if (rows.length && at < rows[rows.length - 1].until) return { rows: [], problem: `Line ${n} of the captions starts before the line above it has ended` };
    rows.push({ at, until, text: m[3].trim().slice(0, 120) });
  }
  return { rows, problem: null };
}
export const readTags = (s: string) => [...new Set(s.split(/[\s,]+/).map(x => x.replace(/^#+/, '')).filter(Boolean))].slice(0, 5);

export const wordsForm = (w?: Words | null): WordsForm => ({ tagline: w?.tagline ?? '', offer: w?.offer ?? '', brand: w?.brand ?? '', hashtags: (w?.hashtags ?? []).map(t => `#${t}`).join(' '), terms: w?.terms ?? '', alt: w?.alt ?? '', captions: captionsText(w?.captions),
  langs: Object.entries(w?.langs ?? {}).map(([code, l]) => ({ code, title: l.title ?? '', body: l.body ?? '', tagline: l.tagline ?? '', offer: l.offer ?? '' })) });
export const wordsProblem = (w: WordsForm): string | null => readCaptions(w.captions).problem ?? (new Set(w.langs.map(l => l.code)).size < w.langs.length ? 'Each language stands in the list once' : null);
/** Only what was typed goes to the server, so an ad without these words looks the same as before. */
export function wordsBody(w: WordsForm): Words {
  const line = (s: string) => s.trim().replace(/\s+/g, ' '), tags = readTags(w.hashtags), rows = readCaptions(w.captions).rows; const langs: Record<string, LangWords> = {};
  for (const l of w.langs) { const v = Object.fromEntries((['title', 'body', 'tagline', 'offer'] as const).map(k => [k, l[k].trim()] as const).filter(([, s]) => s)); if (Object.keys(v).length) langs[l.code] = v; }
  return { ...(line(w.tagline) ? { tagline: line(w.tagline) } : {}), ...(line(w.offer) ? { offer: line(w.offer) } : {}), ...(line(w.brand) ? { brand: line(w.brand) } : {}), ...(tags.length ? { hashtags: tags } : {}),
    ...(line(w.terms) ? { terms: line(w.terms) } : {}), ...(line(w.alt) ? { alt: line(w.alt) } : {}), ...(rows.length ? { captions: rows } : {}), ...(Object.keys(langs).length ? { langs } : {}) };
}

export type Way = { id: string; name: string; line: string; ok: boolean; why: string };
const days = (n: number) => `${n} day${n === 1 ? '' : 's'}`;
export const views = (n: number | null | undefined) => n ? `shown at most ${n.toLocaleString('en-IN')} times a day` : 'no limit on how often it is shown';
/** The ways to pay for an ad, when there is more than one. Empty: the form asks nothing and stays as it was. */
export function ways(a: Allowed | null | undefined): Way[] {
  if (!a || (!a.free.open && !a.gifts.length)) return [];
  return [
    ...a.gifts.map(g => ({ id: `gift:${g.id}`, name: 'Gift from LoopVib', line: `${days(g.days)}, ${views(g.viewsADay)}${g.note ? `. ${g.note}` : ''}`, ok: true, why: '' })),
    ...(a.free.open ? [{ id: 'free', name: 'Free ad', line: `${days(a.free.days)}, ${views(a.free.viewsADay)}${a.free.leftThisMonth == null ? '' : `. ${a.free.leftThisMonth} left this month`}`, ok: a.free.ok, why: a.free.why }] : []),
    ...(a.paid.draft ? [{ id: 'paid', name: 'Paid ad', line: 'You choose the budget and the dates', ok: true, why: a.paid.why }] : []),
  ];
}
/** What a new ad starts with: a paid one, or the free one (or the gift) while paid ads can't be sent. */
export const firstWay = (a: Allowed | null | undefined): string => !a || a.paid.ok ? 'paid' : ways(a).find(w => w.ok && w.id !== 'paid')?.id ?? 'paid';
export const wayOf = (d: { pricing: string; giftId: string }) => d.pricing !== 'free' ? 'paid' : d.giftId ? `gift:${d.giftId}` : 'free';
/** The rules an ad stands under: the gift's own, or the free ones. */
export const rulesOf = (a: Allowed | null | undefined, giftId: string): { days: number; viewsADay: number | null; places: string[]; formats: string[] | null; review: boolean } | null => {
  if (!a) return null; const g = a.gifts.find(x => x.id === giftId);
  return g ? { days: g.days, viewsADay: g.viewsADay || null, places: g.places, formats: null, review: true } : giftId ? null : { days: a.free.days, viewsADay: a.free.viewsADay, places: a.free.places, formats: a.free.formats, review: a.free.review };
};
/** Choosing a way changes only what the server would refuse: the price, the places and a too late end. start and end in ms. */
export function chooseWay<D extends { pricing: string; giftId: string; budget: string; dailyCap: string; placements: string[] }>(d: D, id: string, a: Allowed, start: number, end: number): { d: D; end: number } {
  if (id === 'paid') return { d: { ...d, pricing: d.pricing === 'free' ? 'cpm' : d.pricing, giftId: '', budget: Number(d.budget) > 0 ? d.budget : '500' }, end };
  const giftId = id.startsWith('gift:') ? id.slice(5) : '', r = rulesOf(a, giftId); if (!r) return { d, end };
  const fit = d.placements.filter(p => r.places.includes(p));
  return { d: { ...d, pricing: 'free', giftId, dailyCap: '', placements: fit.length ? fit : r.places.slice(0, 1) }, end: !(end > start) || end - start > r.days * DAY ? start + r.days * DAY : end };
}

export const kindOf = (c: { pricing: string; free?: FreeOf }) => c.pricing !== 'free' ? 'paid' : c.free?.gift ? 'gift' : 'free';
export const byKind = <C extends { pricing: string; free?: FreeOf }>(cs: C[], kind: string) => kind === 'all' ? cs : cs.filter(c => kindOf(c) === kind);
export const SAY_TONE: Record<string, string> = { draft: 'muted', review: 'warn', changes: 'warn', rejected: 'bad', money: 'bad', suspended: 'bad', paused: 'warn', scheduled: 'ok', running: 'ok', ended: 'muted', cancelled: 'muted', archived: 'muted' };
export const mayRenew = (c: { pricing: string; status: string; endAt: number; free?: FreeOf }, now = Date.now()) => c.pricing === 'free' && (c.free?.renewalsLeft ?? 0) > 0 && ['completed', 'active', 'approved'].includes(c.status) && c.endAt <= now;
export const PROFILE_BUTTONS = ['View profile', 'Follow us'];      // they open the business's own profile: no link needed
export const ASK: [string, string, boolean][] = [['numbers', 'The numbers look wrong', true], ['money', 'A money problem', false], ['again', 'Please look at my ad again', true], ['refund', 'I want my money back', false]];
