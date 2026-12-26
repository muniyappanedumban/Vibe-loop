// R114 port: pure parts of creativeTools.tsx (framing guide maths, the server's shouting rule). Tested in test/creativeTools.test.ts.
import { NO_WORDS, wordsForm, type Words, type WordsForm } from './freeAdsModel.ts';
export const SIZES = [['1:1', 1, 'Square · feed'], ['4:5', 0.8, 'Portrait · feed'], ['9:16', 0.5625, 'Full screen'], ['1.91:1', 1.91, 'Landscape · link']] as const;
export type SizeKey = typeof SIZES[number][0];
export const ratioOf = (k: SizeKey) => SIZES.find(x => x[0] === k)![1];

/** The centred frame of `ratio` (w/h) inside a w×h picture, as percentages of the picture (for the overlay). */
export function frameBox(w: number, h: number, ratio: number) {
  let fw = w, fh = w / ratio; if (fh > h) { fh = h; fw = h * ratio; }
  return { left: ((w - fw) / 2 / w) * 100, top: ((h - fh) / 2 / h) * 100, width: (fw / w) * 100, height: (fh / h) * 100 };
}

/** The part of a w×h picture inside a frame (percentages, from frameBox), and the size of the cut photo: at most 2048 on its longer side. */
export function cutTo(w: number, h: number, b: { left: number; top: number; width: number; height: number }, most = 2048) {
  const x = Math.round(w * b.left / 100), y = Math.round(h * b.top / 100), cw = Math.max(1, Math.round(w * b.width / 100)), ch = Math.max(1, Math.round(h * b.height / 100)), k = Math.min(1, most / Math.max(cw, ch));
  return { x, y, w: cw, h: ch, width: Math.max(1, Math.round(cw * k)), height: Math.max(1, Math.round(ch * k)) };
}

/** Server rule mirrored: the same default as SAFETY_DEFAULTS.maxCapsRatio (an admin can change it on the server). */
export const MAX_CAPS_RATIO = 0.6;
export function shouting(text: string, max = MAX_CAPS_RATIO) {
  const letters = [...text].filter(ch => ch.toLowerCase() !== ch.toUpperCase());
  return letters.length >= 12 && letters.filter(ch => ch !== ch.toLowerCase()).length / letters.length > max;
}

// ---------- one version of an ad in its form: new, or a saved one to change ----------
export type VersionFile = { id: string; url: string; name: string; local?: string; headline?: string; link?: string };
export type VersionForm = { format: string; title: string; body: string; cta: string; url: string; media: VersionFile[]; fields: string[]; privacyUrl: string; thankYou?: string; style: string; evName: string; evPlace: string; evStart: string; groupId: string; jobId?: string; productIds?: string; serviceId?: string; words: WordsForm };
export const NEW_VERSION: VersionForm = { format: 'click_to_chat', title: '', body: '', cta: 'Message us', url: '', media: [], fields: ['name', 'phone'], privacyUrl: '', style: 'classic', evName: '', evPlace: '', evStart: '', groupId: '', words: NO_WORDS };
export type SavedVersion = Words & { format: string; title: string; body: string; cta: string; url: string; media?: { mediaId?: string; url?: string; view?: string; kind?: string; headline?: string | null; link?: string | null }[]; leadForm?: { fields?: string[]; privacyUrl?: string; thankYou?: string } | null;
  style?: string | null; event?: { name?: string; place?: string; startAt?: number } | null; group?: { id: string } | null; job?: { id: string } | null; shop?: { items?: { id: string }[] } | null; service?: { id: string } | null };
const FILE: Record<string, string> = { video: 'Video', audio: 'Sound' };
/** A saved version as its form had it: nothing is left behind. An item, job or group the server no longer finds is empty, so it is chosen again. src: a file's address; ist: a time for the form. */
export const formOf = (v: SavedVersion, src: (u: string) => string, ist: (ms: number) => string): VersionForm => ({ ...NEW_VERSION, format: v.format, title: v.title, body: v.body, cta: v.cta, url: v.url,
  media: (v.media ?? []).flatMap((m, i) => m.mediaId ? [{ id: m.mediaId, url: m.url ?? '', name: `${FILE[m.kind ?? ''] ?? 'Picture'} ${i + 1}`, ...(FILE[m.kind ?? ''] || !(m.view ?? m.url) ? {} : { local: src(m.view ?? m.url!) }), ...(m.headline ? { headline: m.headline } : {}), ...(m.link ? { link: m.link } : {}) }] : []),
  fields: v.leadForm?.fields ?? NEW_VERSION.fields, privacyUrl: v.leadForm?.privacyUrl ?? '', ...(v.leadForm?.thankYou ? { thankYou: v.leadForm.thankYou } : {}), style: v.style || 'classic',
  evName: v.event?.name ?? '', evPlace: v.event?.place ?? '', evStart: v.event?.startAt ? ist(v.event.startAt) : '', groupId: v.group?.id ?? '', jobId: v.job?.id ?? '', productIds: (v.shop?.items ?? []).map(x => x.id).join(','), serviceId: v.service?.id ?? '', words: wordsForm(v) });
/** What to say above a saved version that is being changed. */
export const changeNote = (status: string) => status === 'approved' ? 'This one is approved. When you save a change it isn’t shown until it has been checked again. To keep it running, make a copy and change the copy.' : status === 'pending' ? 'This one is being checked. When you save a change, send it again.' : null;

// ---------- the dates of one version ----------
export type Dates = { from: string; until: string };
/** The first wrong thing about the dates, or null. The server checks the same. */
export function datesProblem(d: { from: number | null; until: number | null }, c: { startAt: number; endAt: number }, now = Date.now()): string | null {
  if (d.until != null && d.until <= Math.max(now, d.from ?? 0)) return 'The last day must be after the first one, and not in the past';
  if ((d.from ?? 0) >= c.endAt || (d.until ?? Infinity) <= c.startAt) return 'These dates are outside the dates of the ad';
  return null;
}
export const datesLine = (from: string | null, until: string | null) => from && until ? `Shown from ${from} until ${until}` : from ? `Shown from ${from}` : until ? `Shown until ${until}` : 'Choose when this one is shown';
