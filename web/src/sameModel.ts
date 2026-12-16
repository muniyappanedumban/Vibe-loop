// What the app had alone, on the website too (features.adsSamePages, OFF). Pure (test/same.test.ts).
export type Bill = { type: string; days: number; lines: { code: string; label: string; amount: number }[]; taxPct: number; tax: number; totalMax: number; paymentNeeded: number; refundTerms?: string };
export type Check = { items: { key: 'words' | 'picture' | 'link'; level: 'ok' | 'look' | 'stop'; say: string[] }[]; note: string };
export type Qr = { creativeId: string; code: string; path: string; scans: Record<string, number> };
export type Notice = { id: string; title: string; body: string; at: number; read: boolean; route: string | null };
export type WeekItem = { kind: 'post' | 'ad' | 'message' | 'banner'; id: string; title: string; at: number; until: number | null; state: string; waits: string | null };
export type Week = { from: number; until: number; items: WeekItem[]; festivals: { name: string; at: number; states: string[] }[] };
export type Bundle = { name: string; line: string; placements: string[]; days: number; price: number };
type F = Record<string, unknown> | null | undefined;
export const same = (f: F, key?: string): boolean => f?.adsSamePages === true && (!key || f?.[key] === true);
export const scans = (s: Record<string, number> | null | undefined) => Object.values(s ?? {}).reduce((a, n) => a + (n > 0 ? n : 0), 0);
export const qrLink = (api: string, path: string) => `${api.replace(/\/+$/, '')}/${path.replace(/^\/+/, '')}`;
export const CHECK = { words: 'Words', picture: 'Picture', link: 'Link' } as const, LEVEL = { ok: 'Fine', look: 'Look again', stop: 'Will get a no' } as const;
export const KIND = { post: 'Post', ad: 'Ad', message: 'Message', banner: 'Banner' } as const;
/** A notice carries the app's page name; the website has its own page for the same thing. Others get no link. */
const PAGE: Record<string, string> = { Business: '#/campaigns', BusinessCampaign: '#/campaigns', BusinessBilling: '#/billing', BusinessLeads: '#/leads', BusinessTeam: '#/team', AdsPlan: '#/plan' };
export const noticeLink = (route: string | null): string | null => route && Object.hasOwn(PAGE, route) ? PAGE[route] : null;
export const waitsFor = (w: string) => w === 'you' ? 'you' : w === 'second' ? 'a second person of your team' : w;
const day = (ms: number) => new Date(ms + 19_800_000).toISOString().slice(0, 10);
/** Seven days from Monday, each with what starts or goes out on it; an ad that began earlier stands on the first day. */
export const daysOf = (w: Week) => Array.from({ length: 7 }, (_, i) => { const at = w.from + i * 86_400_000, d = day(at); return { at, items: w.items.filter(x => day(Math.max(x.at, w.from)) === d), festivals: w.festivals.filter(x => day(x.at) === d) }; });
