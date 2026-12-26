// Ads, owner's text of 26 Dec (ADS_GAPS_26DEC.md), app side: free ads and gifts apart from paid ones (G1), the extra words of an
// ad (G3), links with a check before sending (G6), one plain status word with its reason (G10), help about one ad (G11), and words
// for everybody: what the picture shows, lines under a video, the same words in more languages (G12).
// The rules are the website's (web/src/freeAdsModel.ts, vibeloop4), so that both say the same. GET /ads/allowed decides what this
// account may do; nothing here decides it. An older server (404) leaves every screen as it was. Pure: no network, no React.

import type { VideoEdit } from '../components/VideoClip';
import { istDay, istTime } from '../lib/meetings';
import { plural } from '../lib/plural';

export type FreeRules = { open: boolean; ok: boolean; why: string; leftThisMonth: number | null; days: number; viewsADay: number | null; running: number; renewals: number;
  formats: string[] | null; places: string[]; states: string[]; review: boolean };
export type Gift = { id: string; days: number; viewsADay: number; places: string[]; until: number; note?: string | null };
export type Allowed = { accountName?: string; free: FreeRules; paid: { ok: boolean; why: string; draft: boolean }; gifts: Gift[]; links: string[]; linkNames?: Record<string, string>;
  linkCheck?: boolean; tagline: boolean; taglines?: boolean; access?: boolean; moreButtons?: string[]; help?: boolean; versionDates?: boolean };
export type Say = { key: string; label: string; reason?: string; by?: string; from?: number };
export type FreeOf = { viewsADay: number | null; days: number | null; gift: boolean; renewalsLeft: number };
export type CaptionLine = { at: number; until: number; text: string };
export type LangWords = { title?: string; body?: string; tagline?: string; offer?: string; cta?: string };
export type Words = { tagline?: string; offer?: string; brand?: string; hashtags?: string[]; /** the conditions of the offer */ terms?: string; alt?: string; captions?: CaptionLine[]; langs?: Record<string, LangWords> };
/** The words as they stand in the form: hashtags and captions are typed as text. */
export type LangForm = { code: string; title: string; body: string; tagline: string; offer: string };
export type WordsForm = { tagline: string; offer: string; brand: string; hashtags: string; terms: string; alt: string; captions: string; langs: LangForm[] };
export const NO_WORDS: WordsForm = { tagline: '', offer: '', brand: '', hashtags: '', terms: '', alt: '', captions: '', langs: [] };
export const WORD_MAX = { tagline: 80, offer: 60, brand: 60, terms: 300, alt: 200, title: 80, body: 500, caption: 120 } as const;
/** The languages an ad may also be in (the server's list). English names, as on the website. */
export const LANGUAGES: [string, string][] = [['en', 'English'], ['ta', 'Tamil'], ['hi', 'Hindi'], ['te', 'Telugu'], ['kn', 'Kannada'], ['ml', 'Malayalam'], ['mr', 'Marathi'],
  ['bn', 'Bengali'], ['gu', 'Gujarati'], ['pa', 'Punjabi'], ['or', 'Odia'], ['as', 'Assamese'], ['ur', 'Urdu']];

/** A usable answer of GET /ads/allowed, or null: anything else (an older server, a cut answer) leaves the form as it was. */
export function readAllowed(r: any): Allowed | null {
  if (!r || typeof r !== 'object' || !r.free || typeof r.free !== 'object' || !r.paid || typeof r.paid !== 'object') return null;
  const list = (x: unknown) => (Array.isArray(x) ? x.filter(v => typeof v === 'string') : []);
  return { ...r, gifts: Array.isArray(r.gifts) ? r.gifts.filter((g: any) => g && typeof g.id === 'string') : [], links: list(r.links), tagline: r.tagline === true,
    paid: { ok: r.paid.ok === true, why: String(r.paid.why ?? ''), draft: r.paid.draft !== false },
    free: { ...r.free, open: r.free.open === true, ok: r.free.ok === true, why: String(r.free.why ?? ''), places: list(r.free.places), formats: Array.isArray(r.free.formats) ? list(r.free.formats) : null } };
}

// ---- G1: free ads and gifts. A free one is pricing "free", budget 0, no daily cap; it never touches money.
export type Way = { id: string; kind: 'gift' | 'free' | 'paid'; days: number | null; viewsADay: number | null; left: number | null; note: string; ok: boolean; why: string };
/** The ways to pay for an ad, when there is more than one. Empty: the form asks nothing and stays as it was. */
export function ways(a: Allowed | null | undefined): Way[] {
  if (!a || (!a.free.open && !a.gifts.length)) return [];
  return [
    ...a.gifts.map(g => ({ id: `gift:${g.id}`, kind: 'gift' as const, days: g.days, viewsADay: g.viewsADay || null, left: null, note: (g.note ?? '').trim(), ok: true, why: '' })),
    ...(a.free.open ? [{ id: 'free', kind: 'free' as const, days: a.free.days, viewsADay: a.free.viewsADay, left: a.free.leftThisMonth, note: '', ok: a.free.ok, why: a.free.why }] : []),
    ...(a.paid.draft ? [{ id: 'paid', kind: 'paid' as const, days: null, viewsADay: null, left: null, note: '', ok: true, why: a.paid.why }] : []),
  ];
}
/** What a new ad starts with: a paid one, or the free one (or the gift) while paid ads can't be sent. */
export const firstWay = (a: Allowed | null | undefined): string => !a || a.paid.ok ? 'paid' : ways(a).find(w => w.ok && w.id !== 'paid')?.id ?? 'paid';
export const giftOf = (way: string) => (way.startsWith('gift:') ? way.slice(5) : '');
/** What to say at the budget of a paid ad while paid ads can't be sent; null = nothing to say. `stop`: this kind of account has none at all,
 *  so not even a draft; otherwise one can be prepared and is kept. */
export const paidNote = (a: Allowed | null | undefined): { text: string; stop: boolean } | null => !a || a.paid.ok ? null : { text: a.paid.why, stop: !a.paid.draft };
export type FreeLimits = { days: number; viewsADay: number | null; places: string[]; formats: string[] | null; review: boolean };
/** The rules an ad stands under: the gift's own, or the free ones. */
export const rulesOf = (a: Allowed | null | undefined, giftId: string): FreeLimits | null => {
  if (!a) return null; const g = a.gifts.find(x => x.id === giftId);
  return g ? { days: g.days, viewsADay: g.viewsADay || null, places: g.places, formats: null, review: true } : giftId ? null : { days: a.free.days, viewsADay: a.free.viewsADay, places: a.free.places, formats: a.free.formats, review: a.free.review };
};
/** Choosing a way changes only what the server would refuse: the places and a run longer than allowed. null: the way is gone. */
export function fitWay(id: string, a: Allowed, places: string[], days: number): { pricing: 'cpm' | 'free'; giftId: string; places: string[]; days: number } | null {
  if (id === 'paid') return { pricing: 'cpm', giftId: '', places, days };
  const giftId = giftOf(id), r = rulesOf(a, giftId); if (!r) return null;
  const fit = places.filter(p => r.places.includes(p));
  return { pricing: 'free', giftId, places: fit.length ? fit : r.places.slice(0, 1), days: Math.max(1, Math.min(days, r.days)) };
}
/** Inside its free rules? The first thing that is not; null = fine. The server checks the same and has the last word. */
export function freeProblem(r: FreeLimits | null, places: string[], days: number): string | null {
  if (!r) return null;
  if (days > r.days) return `A free ad runs at most ${r.days} ${plural(r.days, 'day', 'days')}`;
  if (places.some(p => !r.places.includes(p))) return 'A free ad runs only in the places shown';
  return null;
}
/** The kinds this ad could be (a chat, a form), when the free rules name kinds: null = one of them is allowed. Said before the work is done, not after. */
export const freeKindProblem = (r: FreeLimits | null, could: string[]): string | null =>
  !r?.formats || !could.length || could.some(k => r.formats!.includes(k)) ? null : `A free ad can be: ${r.formats.map(formatName).join(', ')}`;
/** The run lengths offered: the usual ones, cut to the free limit (and the limit itself when it isn't one of them). */
export function runChoices(maxDays: number | null | undefined, now: number): number[] {
  const base = [3, 7, 14, 30];
  if (maxDays == null) return base.includes(now) ? base : [...base, now];
  const cut = base.filter(d => d <= maxDays);
  return [...new Set([...cut, maxDays])].sort((x, y) => x - y);
}
export const isFreeAd = (c: { pricing?: string | null } | null | undefined) => c?.pricing === 'free';
export const kindOf = (c: { pricing?: string | null; free?: FreeOf | null }) => c.pricing !== 'free' ? 'paid' : c.free?.gift ? 'gift' : 'free';
/** "Run it once more": a free ad that ended and still has renewals left. */
export const mayRenew = (c: { pricing?: string | null; status: string; endAt: number; free?: FreeOf | null }, now = Date.now()) =>
  c.pricing === 'free' && (c.free?.renewalsLeft ?? 0) > 0 && ['completed', 'active', 'approved'].includes(c.status) && c.endAt <= now;
const FORMAT_NAMES: Record<string, string> = { flick: 'Short video', blink: 'Story', click_to_chat: 'Click to chat', lead_form: 'Lead form', group_invite: 'Group invite', banner_ad: 'Banner',
  job_ad: 'Job', product_ad: 'Product', service_ad: 'Service', collection_ad: 'Collection' };
/** Kinds of ad in plain words; flick and blink are "Short video" and "Story", so "Video" never stands there twice. */
export const formatName = (f: string) => FORMAT_NAMES[f] ?? (f.charAt(0).toUpperCase() + f.slice(1)).replace(/_/g, ' ');

const PLACE_NAMES: Record<string, string> = { feed: 'Glow stream', explore: 'Roam', search: 'Search', flicks: 'Between videos', blinks: 'Between stories', video_pre: 'Before a video', video_post: 'After a video' };
/** Where a free ad runs, in the app's own words. */
export const placeName = (p: string) => PLACE_NAMES[p] ?? p;

// ---- G10: one plain word for every status, the server's ("say" on every campaign answer), with the reason.
export const SAY_TONE: Record<string, 'muted' | 'warn' | 'bad' | 'ok'> = { draft: 'muted', review: 'warn', changes: 'warn', rejected: 'bad', money: 'bad', suspended: 'bad', paused: 'warn',
  scheduled: 'ok', running: 'ok', ended: 'muted', cancelled: 'muted', archived: 'muted', approved: 'ok' };
const SAID: Record<string, [string, string]> = { draft: ['draft', 'Draft'], pending: ['review', 'Being checked'], changes: ['changes', 'Needs changes'], rejected: ['rejected', 'Not approved'],
  paused: ['paused', 'On hold'], approved: ['approved', 'Approved'], active: ['running', 'Running'], completed: ['ended', 'Ended'], ended: ['ended', 'Ended'], cancelled: ['cancelled', 'Stopped'],
  archived: ['archived', 'Archived'], on_hold: ['suspended', 'On hold by LoopVib'], suspended: ['suspended', 'On hold by LoopVib'], money: ['money', 'On hold: not enough money'] };
type HasStatus = { status?: string | null; say?: Say | null; reviewNote?: string | null; startAt?: number | null; endAt?: number | null };
/** The server's word when the answer has one; else the same words from the status (an older server, a boost). */
export function sayOf(c: HasStatus | null | undefined, now = Date.now()): Say {
  if (c?.say && typeof c.say.label === 'string' && c.say.label) return c.say;
  const st = String(c?.status ?? ''), why = (c?.reviewNote ?? '').trim();
  if (st === 'changes') return { key: 'changes', label: 'Needs changes', reason: why || 'Our team asked for a change' };
  if (st === 'rejected') return { key: 'rejected', label: 'Not approved', reason: why || 'Ask us why in Help' };
  if ((st === 'approved' || st === 'active') && c?.startAt && c?.endAt) {
    if (now >= c.endAt) return { key: 'ended', label: 'Ended' };
    return now < c.startAt ? { key: 'scheduled', label: 'Scheduled', from: c.startAt } : { key: 'running', label: 'Running' };
  }
  const [key, label] = SAID[st] ?? [st, st ? (st.charAt(0).toUpperCase() + st.slice(1)).replace(/_/g, ' ') : ''];
  return { key, label };
}

// ---- G11: help about one ad opens a help ticket with the ad attached (POST /business/campaigns/{id}/ask).
/** [what, words, may be asked about a free ad]: nothing was paid for a free one, so no money questions. */
export const ASK: [string, string, boolean][] = [['numbers', 'The numbers look wrong', true], ['money', 'A money problem', false], ['again', 'Please look at my ad again', true], ['refund', 'I want my money back', false]];
export const asksFor = (free: boolean) => ASK.filter(([, , onFree]) => !free || onFree);
export const ASK_MIN = 10, ASK_MAX = 1500;

// ---- G3 and G12: the extra words. All optional; only what was typed goes to the server.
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
    rows.push({ at, until, text: m[3].trim().slice(0, WORD_MAX.caption) });
  }
  return { rows, problem: null };
}
/** "#Diwali sale, #diwali" -> ["Diwali", "sale"]: at most 5, no repeats (the server keeps the first of two that differ only in capitals). */
export const readTags = (s: string) => {
  const out: string[] = [];
  for (const x of s.split(/[\s,]+/).map(t => t.replace(/^#+/, '')).filter(Boolean)) if (!out.some(o => o.toLowerCase() === x.toLowerCase())) out.push(x);
  return out.slice(0, 5);
};
const TAG = /^[\p{L}\p{N}][\p{L}\p{N}\u0900-\u0dff_\u200c\u200d]{0,29}$/u;      // the server's rule: one word of letters (any language) and numbers, at most 30
export const tagProblem = (tags: string[]): string | null => { const bad = tags.find(t => !TAG.test(t)); return bad ? `A hashtag is one word of letters and numbers, at most 30: “${bad.slice(0, 40)}”` : null; };
export const wordsForm = (w?: Words | null): WordsForm => ({ tagline: w?.tagline ?? '', offer: w?.offer ?? '', brand: w?.brand ?? '', hashtags: (w?.hashtags ?? []).map(t => `#${t}`).join(' '), terms: w?.terms ?? '',
  alt: w?.alt ?? '', captions: captionsText(w?.captions),
  langs: Object.entries(w?.langs ?? {}).map(([code, l]) => ({ code, title: l.title ?? '', body: l.body ?? '', tagline: l.tagline ?? '', offer: l.offer ?? '' })) });
export const wordsProblem = (w: WordsForm): string | null => tagProblem(readTags(w.hashtags)) ?? readCaptions(w.captions).problem
  ?? (new Set(w.langs.map(l => l.code)).size < w.langs.length ? 'Each language stands in the list once' : null);
export function wordsBody(w: WordsForm): Words {
  const line = (s: string) => s.trim().replace(/\s+/g, ' '), tags = readTags(w.hashtags), rows = readCaptions(w.captions).rows; const langs: Record<string, LangWords> = {};
  for (const l of w.langs) { const v = Object.fromEntries((['title', 'body', 'tagline', 'offer'] as const).map(k => [k, l[k].trim()] as const).filter(([, s]) => s)); if (Object.keys(v).length) langs[l.code] = v; }
  return { ...(line(w.tagline) ? { tagline: line(w.tagline) } : {}), ...(line(w.offer) ? { offer: line(w.offer) } : {}), ...(line(w.brand) ? { brand: line(w.brand) } : {}), ...(tags.length ? { hashtags: tags } : {}),
    ...(line(w.terms) ? { terms: line(w.terms) } : {}), ...(line(w.alt) ? { alt: line(w.alt) } : {}), ...(rows.length ? { captions: rows } : {}), ...(Object.keys(langs).length ? { langs } : {}) };
}
/** Only the parts that are on for this account: tagline (adsTagline) and the words for everybody (adsAccess). */
export function partsOf(w: Words, on: { tagline: boolean; access: boolean }): Words {
  const out: Words = {};
  if (on.tagline) { if (w.tagline) out.tagline = w.tagline; if (w.offer) out.offer = w.offer; if (w.brand) out.brand = w.brand; if (w.hashtags) out.hashtags = w.hashtags; if (w.terms) out.terms = w.terms; }
  if (on.access) { if (w.alt) out.alt = w.alt; if (w.captions) out.captions = w.captions; if (w.langs) out.langs = w.langs; }
  return out;
}
/** The words of an ad as people see it (the server may send them on the ad or on its creative). */
export function wordsOf(ad: any): Words {
  const cr = ad?.creative ?? {}; const pick = (k: 'tagline' | 'offer' | 'brand' | 'terms') => { const v = ad?.[k] ?? cr?.[k]; return typeof v === 'string' && v.trim() ? v.trim() : undefined; };
  const tags = ad?.hashtags ?? cr?.hashtags;
  return { tagline: pick('tagline'), offer: pick('offer'), brand: pick('brand'), hashtags: Array.isArray(tags) ? tags.filter((t: unknown) => typeof t === 'string' && t).slice(0, 5) : undefined, terms: pick('terms') };
}
/** What an ad says about itself ("about"): the kind of business and the last day it runs. */
export function aboutOf(ad: any): { category: string; until: number } | null {
  const a = ad?.about, category = typeof a?.category === 'string' && a.category !== 'other' ? a.category : '', until = Number.isFinite(a?.until) && a.until > 0 ? a.until : 0;
  return category || until ? { category, until } : null;
}
export const altOf = (ad: any): string | undefined => { const v = ad?.alt ?? ad?.creative?.alt; return typeof v === 'string' && v.trim() ? v.trim().slice(0, WORD_MAX.alt) : undefined; };

/** The lines under an ad video in the shape the shared player draws (components/VideoClip); undefined = none. `up`: how far from the bottom, where words cover it. */
export function captionEdit(ad: any, up?: number): VideoEdit | undefined {
  const rows = Array.isArray(ad?.captions) ? ad.captions : Array.isArray(ad?.creative?.captions) ? ad.creative.captions : [];
  const captions = rows.filter((r: any) => r && typeof r.text === 'string' && r.text.trim() && Number.isFinite(r.at) && Number.isFinite(r.until) && r.until > r.at)
    .map((r: any) => ({ text: r.text.trim(), at: r.at, until: r.until, align: 'center' as const, style: 'clean' as const, ...(up ? { up } : {}) }));
  return captions.length ? { trimStart: 0, trimEnd: 0, speed: 1, captions } : undefined;
}
/** They open the business's own profile, so they need no link: the server sends whose profile it is with every ad (ads_links.of_ad). */
export const PROFILE_BUTTONS = ['View profile', 'Follow us'];
/** The more buttons to offer for this look: none for a chat ad (it has its own). */
export const buttonsFor = (more: string[], look: string | null): string[] => look === 'click_to_chat' ? [] : more;

// ---- G6: links. Every ad may have one, none needs one. What a link opens and whether it is allowed is the server's word
// (POST /business/ads/link-check); the names of other apps come only from the server (linkNames).
const LINK_WORDS: Record<string, string> = { inside: 'A page inside LoopVib', website: 'Website', play: 'Android app', appstore: 'iPhone app', other: 'Another app or map' };
export const linkName = (kind: string, names?: Record<string, string> | null) => names?.[kind] ?? LINK_WORDS[kind] ?? kind;
const OURS = ['loopvib.app', 'vibeloop.app'];
const SHORT = ['bit.ly', 'tinyurl.com', 'goo.gl', 't.co', 'ow.ly', 'is.gd', 'buff.ly', 'cutt.ly', 'rb.gy', 'shorturl.at', 'tiny.cc', 'rebrand.ly', 's.id', 't.ly'];
// No user@host links: "https://loopvib.app@other.site" would look like LoopVib and open somewhere else.
const hostOf = (url: string): string | null => { const m = /^https:\/\/([^/?#:@\s]+)(?::\d+)?(?:[/?#]|$)/i.exec(url.trim()); return m ? m[1].toLowerCase().replace(/\.$/, '').replace(/^www\./, '') : null; };
const under = (h: string, list: string[]) => list.some(x => h === x || h.endsWith('.' + x));
/** The quick look the phone makes by itself, in the server's words; null = fine as far as the phone can tell. An empty link is fine. */
export function linkShape(url: string): string | null {
  const u = url.trim(); if (!u) return null;
  if (!/^https:\/\//i.test(u)) return 'A link starts with https://';
  const h = hostOf(u); if (!h) return 'A link starts with https:// and has a site name after it';
  if (under(h, SHORT) && !under(h, ['maps.app.goo.gl'])) return 'This short link hides where it goes. Use the full address';
  return null;
}
/** What the person sees before sending: the site, the page, and whether the link stays in LoopVib. */
export function linkPreview(url: string): { host: string; path: string; inside: boolean } | null {
  const h = hostOf(url); if (!h) return null;
  const path = url.trim().replace(/^https:\/\/[^/?#]+/i, '') || '/';
  return { host: h, path: path.length > 60 ? path.slice(0, 57) + '…' : path, inside: under(h, OURS) };
}
/** POST /business/ads/link-check's answer, or null when it isn't one. */
export type LinkCheck = { ok: boolean; why: string; kind?: string; name?: string; host?: string; title?: string | null; description?: string | null; image?: string | null; read?: boolean };
export const readLinkCheck = (r: any): LinkCheck | null => (r && typeof r === 'object' && typeof r.ok === 'boolean' ? { ...r, why: String(r.why ?? '') } : null);

// ---- The dates of one version (PUT /business/creatives/{id}/dates): the festival picture from Friday to Sunday, the usual one before and after. India time.
/** "25-12-2026" or "25-12-2026 18:30". A day alone means its first minute, as an end its last one. null: nothing typed; NaN: not a real date. */
export function readIst(typed: string, end = false): number | null {
  const [day, time] = typed.trim().split(/\s+/); if (!day) return null;
  return istTime(day, time ?? (end ? '23:59' : '00:00')) ?? NaN;
}
export const istText = (ms?: number | null): string => (ms ? `${istDay(ms)} ${new Date(ms + 330 * 60_000).toISOString().slice(11, 16)}` : '');
/** The first wrong thing about the dates, in the website's words (creativeModel.ts); null = fine. The server checks the same. */
export function datesProblem(d: { from: number | null; until: number | null }, c: { startAt: number; endAt: number }, now = Date.now()): string | null {
  if (Number.isNaN(d.from) || Number.isNaN(d.until)) return 'Write a date like 25-12-2026, or with a time: 25-12-2026 18:30';
  if (d.until != null && d.until <= Math.max(now, d.from ?? 0)) return 'The last day must be after the first one, and not in the past';
  if ((d.from ?? 0) >= c.endAt || (d.until ?? Infinity) <= c.startAt) return 'These dates are outside the dates of the ad';
  return null;
}
