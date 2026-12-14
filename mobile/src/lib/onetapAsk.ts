// Rules of One Tap requests (server: backend/app/onetap_requests.py; the same fields and limits). A request is a request: nothing here says booked or paid.
import { toIsoDate } from './whenField';

export const KINDS = ['flights', 'hotels', 'grocery', 'gifts', 'parcel', 'deals'] as const;
export type Kind = typeof KINDS[number];
export type Field = { name: string; type: 'area' | 'text' | 'date' | 'people' | 'size'; max: number; lines?: boolean };
export const SIZES = ['small', 'medium', 'large'] as const;
export const FIELDS: Record<Kind, Field[]> = {
  flights: [{ name: 'from', type: 'area', max: 60 }, { name: 'to', type: 'area', max: 60 }, { name: 'date', type: 'date', max: 10 }, { name: 'people', type: 'people', max: 2 }],
  hotels: [{ name: 'town', type: 'area', max: 60 }, { name: 'from', type: 'date', max: 10 }, { name: 'to', type: 'date', max: 10 }, { name: 'people', type: 'people', max: 2 }],
  grocery: [{ name: 'items', type: 'text', max: 1000, lines: true }],
  gifts: [{ name: 'occasion', type: 'text', max: 80 }, { name: 'what', type: 'text', max: 400, lines: true }, { name: 'by', type: 'date', max: 10 }],
  parcel: [{ name: 'from', type: 'area', max: 60 }, { name: 'to', type: 'area', max: 60 }, { name: 'size', type: 'size', max: 6 }],
  deals: [{ name: 'question', type: 'text', max: 400, lines: true }],      // the offer itself is picked, not typed
};
/** Only the kinds the server says are on, in one fixed order; a word this app doesn't know is left out. */
export const kindsOf = (on: readonly string[] | null | undefined): Kind[] => KINDS.filter(k => (on ?? []).includes(k));

export type Body = Record<string, string | number>;
export type Why = 'empty' | 'date' | 'order' | 'people' | 'same';
const DAY = 86_400_000;
/** India's day, as YYYY-MM-DD. */
export const indiaDay = (now: number) => new Date(now + 19_800_000).toISOString().slice(0, 10);
/** What was typed, as the server takes it; or the first field that isn't right, and why. */
export function bodyOf(kind: Kind, typed: Record<string, string>, offer: string | null, now: number): { body: Body } | { field: string; why: Why } {
  const body: Body = {};
  for (const f of FIELDS[kind]) {
    const v = (typed[f.name] ?? '').trim(); if (!v) return { field: f.name, why: 'empty' };
    if (f.type === 'date') { const d = toIsoDate(v); if (!d || d < indiaDay(now) || d > indiaDay(now + 365 * DAY)) return { field: f.name, why: 'date' }; body[f.name] = d; }
    else if (f.type === 'people') { const n = /^\d{1,2}$/.test(v) ? Number(v) : 0; if (n < 1 || n > 20) return { field: f.name, why: 'people' }; body[f.name] = n; }
    else if (f.type === 'size') { if (!(SIZES as readonly string[]).includes(v)) return { field: f.name, why: 'empty' }; body[f.name] = v; }
    else body[f.name] = v;
  }
  if (kind === 'hotels' && body.to <= body.from) return { field: 'to', why: 'order' };
  const plain = (x: unknown) => String(x).toLowerCase().replace(/\s+/g, ' ');
  if ((kind === 'flights' || kind === 'parcel') && plain(body.from) === plain(body.to)) return { field: 'to', why: 'same' };
  if (kind === 'deals') { if (!offer) return { field: 'offer', why: 'empty' }; body.offer = offer; }
  return { body };
}

const hex = (b: Uint8Array) => Array.from(b, x => x.toString(16).padStart(2, '0')).join('');
/** The key of one request: the same contents to the same shop keep it, so a second tap or a try after a lost answer is never a second request. Other contents get a new one. */
export function keyFor(old: { of: string; key: string } | null, of: string, random: (n: number) => Uint8Array): { of: string; key: string } {
  return old && old.of === of ? old : { of, key: hex(random(16)) };
}

export type Ask = { id: string; kind: Kind; state: string; at: number; updatedAt: number; with: string | null; fields: Body & { offerText?: string }; words: string | null; price: number | null; moves: string[]; chat: boolean };
/** Pages are added to the end; one seen again keeps its place and takes the newer content. */
export function addAsks(old: Ask[], more: Ask[]): Ask[] { const by = new Map(old.map(a => [a.id, a])); for (const a of more) by.set(a.id, a); return [...by.values()]; }
