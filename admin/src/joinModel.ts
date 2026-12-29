// Joining and fees: the pure part, for node tests.
export const rupee = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
export type Kind = { kind: string; name?: string; switch: string; on: boolean; code: string; price: number; active: boolean; draft: { price?: number; active?: boolean } | null; rules: number };
const NAME: Record<string, [string, string]> = { join: ['First account', 'Once, before the home page'], second: ['Another account', 'Once, for each next account of the same person'], creator: ['Creator edition', 'For each period of the level'], brand: ['Brand edition', 'For each period, after a staff yes'] };
/** What it is called and when it is paid. Other parts of the server add kinds of their own (Catering has eight): one this list doesn't know keeps the server's name, and never closes the page. */
export const kindWords = (k: Pick<Kind, 'kind' | 'name' | 'code'>): [string, string] => NAME[k.kind] ?? [k.name || k.code, k.kind.startsWith('cater_') ? 'Catering and events. One switch for all of these' : 'Set by another part of LoopVib'];
/** Rupees as typed to paise; null when it isn't an amount between ₹1 and ₹1,00,000. */
export const toPaise = (s: string): number | null => { if (!/^\d{1,6}(\.\d{1,2})?$/.test(s.trim())) return null; const p = Math.round(Number(s) * 100); return p >= 100 && p <= 10_000_000 ? p : null; };
/** What a person pays now, in words. */
export const nowWords = (k: Pick<Kind, 'on' | 'active' | 'price' | 'rules'>): string => !k.on ? 'Free: the switch is off' : k.active && k.price > 0 ? rupee(k.price) : k.rules ? 'Free, except where a place or person has its own price' : 'Free: no amount yet';
export type Places = { all: boolean; states: string[]; zones: string[]; districts: string[]; cities: string[]; pins: string[] };
export const LISTS: [keyof Omit<Places, 'all'>, string, string][] = [['states', 'States', 'TN, KA'], ['zones', 'Zones', 'IN-SOUTH'], ['districts', 'Districts', 'Dharmapuri'], ['cities', 'Cities', 'Dharmapuri'], ['pins', 'PIN codes', '636701']];
/** Where the fee is asked, in words; nothing chosen = nobody pays. */
export const placeWords = (p: Places): string => p.all ? 'Everywhere in India' : LISTS.map(([k, l]) => p[k].length ? `${l}: ${p[k].join(', ')}` : '').filter(Boolean).join(' · ') || 'Nowhere yet: nobody pays';
/** Ways to pay online and in cash, in words (pay_methods.WAYS). */
export const WAY: Record<string, string> = { upi: 'UPI', card: 'Cards', netbanking: 'Net banking', wallet: 'Wallets', cash: 'Cash' };
export type Health = { providers: Record<string, { stuck: number }>; look?: { id: string; kind: string; amount: number; status: string; at: number; testMode: boolean; twice: boolean; why: string }[] };
export type Msg = { at: number; gateway: string; result: string; order?: string | null; why?: string; n: number };
/** What stands on top of the payments page: how many wait too long, may be paid twice, or had a message that failed. Null = not known, never 0. */
export const troubles = (h: Health | null, m: Msg[] | null, since: number) => ({
  stuck: h ? Object.values(h.providers).reduce((n, p) => n + p.stuck, 0) : null, twice: h?.look ? h.look.filter(x => x.twice).length : null, unclear: h?.look ? h.look.filter(x => !x.twice).length : null,
  failed: m ? m.filter(x => x.at >= since && (x.result === 'failed' || x.result === 'refused')).reduce((n, x) => n + Math.max(1, x.n || 1), 0) : null });
export type Cash = { what: string; name: string; switch: string; on: boolean; some: boolean; most: number; needs: string | null };
export type PayKind = { kind: string; name: string; switch: string; on: boolean; some: boolean; paused: boolean; page: number; notice: number; grace: number; tries?: number; ways?: string[]; people?: number; amount?: boolean };
/** Minutes a payment page stays open, in words. */
export const pageWords = (m: number): string => m >= 1440 && m % 1440 === 0 ? `${m / 1440} ${m === 1440 ? 'day' : 'days'}` : m >= 60 && m % 60 === 0 ? `${m / 60} ${m === 60 ? 'hour' : 'hours'}` : `${m} minutes`;
/** Where a kind is seen now: the main switch wins, then its own switch, then who it is opened for. */
export const seenBy = (main: boolean, k: Pick<PayKind, 'on' | 'some' | 'paused'>): string => !main || !(k.on || k.some) ? 'Nobody sees it' : k.paused ? 'Stopped: nobody can pay' : k.on ? 'Everybody' : 'Only where you opened it';
