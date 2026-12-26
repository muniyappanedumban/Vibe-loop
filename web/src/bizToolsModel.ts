// Plain parts of three business tools (bizTools.tsx): automatic top-up, events sent to the business's own system, the public page. Pure; test/bizTools.test.ts.
export type Auto = { enabled: boolean; thresholdPaise: number; amountPaise: number; monthlyCapPaise: number; mandate: unknown; switch: boolean; usedThisMonth: number };
export type Hook = { url: string; on: boolean; events?: string[]; hasSecret: boolean; secretHint?: string | null; log: { id: string; event: string; at: number; try?: number; result: string }[] };
export type Page = { on: boolean; about: string; path: string; open: boolean };

const paise = (s: string) => { const t = s.trim(); return /^\d{1,7}(\.\d{1,2})?$/.test(t) ? Math.round(Number(t) * 100) : NaN; };
/** The three amounts as typed (rupees) -> what the server keeps, or the one thing to put right. */
export function readAuto(below: string, amount: string, cap: string, min: number): { thresholdPaise: number; amountPaise: number; monthlyCapPaise: number } | string {
  const t = paise(below), a = paise(amount), c = paise(cap);
  if (!(t > 0)) return 'Type the balance at which money is added, in rupees.';
  if (!(a >= min)) return `Add at least ₹${(min / 100).toLocaleString('en-IN')} each time.`;
  if (!(c >= a)) return 'The most in one month must be at least one top-up.';
  return { thresholdPaise: t, amountPaise: a, monthlyCapPaise: c };
}
const EVENT_WORDS: Record<string, string> = { 'lead.created': 'New lead', ping: 'Test', 'message.sent': 'Message sent', 'consent.yes': 'Said yes', 'consent.stopped': 'Pressed Stop' };
export const eventName = (e: string) => EVENT_WORDS[e] ?? 'Event';
/** The server's result line -> words and whether it arrived. */
export function resultText(r: string): { ok: boolean; text: string } {
  if (r.startsWith('delivered')) return { ok: true, text: 'Received' };
  if (r.startsWith('given up')) return { ok: false, text: 'Not received, stopped trying' };
  if (r.startsWith('dropped')) return { ok: false, text: 'Not sent, events were off' };
  return { ok: false, text: 'Not received, we try again later' };
}
export const hookProblem = (url: string) => { try { const u = new URL(url.trim()); return u.protocol === 'https:' ? '' : 'The address must start with https://'; } catch { return 'Type the full address, starting with https://'; } };
export const pageLink = (apiBase: string, path: string) => `${apiBase.replace(/\/+$/, '')}/_site${path}`;

// The website page of a business (biz_webpage.py)
export type WebPage = { word: string; title: string; desc: string; about: string; image: string | null; imageText: string; contact: string; search: boolean; parts: { title: string; text: string }[]; at?: number };
export type Web = { raji?: boolean; name: string; shown: boolean; state: 'empty' | 'draft' | 'waiting' | 'refused' | 'live'; reason: string | null; publishAt: number | null; draft: WebPage; live: WebPage | null; next: { at: number } | null; path: string;
  old: { n: number; until: number; title: string }[]; visits: { day: string; n: number }[]; ads?: { name: string; path: string }[] };
export function webState(w: Pick<Web, 'state' | 'next'>): { word: string; tone: 'ok' | 'warn' | 'muted' } {
  if (w.state === 'waiting') return { word: 'Being checked', tone: 'warn' };
  if (w.state === 'refused') return { word: 'Needs a change', tone: 'warn' };
  if (w.state === 'live') return w.next ? { word: 'Checked, waits for its time', tone: 'ok' } : { word: 'Checked', tone: 'ok' };
  return { word: w.state === 'draft' ? 'Draft' : 'Not started', tone: 'muted' };
}
/** The one thing to put right before the page is saved, or ''. The server checks the same again. */
export function webProblem(p: WebPage): string {
  if (p.word && !/^[a-z0-9][a-z0-9-]{1,38}[a-z0-9]$/.test(p.word)) return 'The address word has 3 to 40 small letters, digits or dashes, and no dash at the start or end.';
  if (p.parts.some(x => !x.title.trim() || !x.text.trim())) return 'Every part needs a title and some words. Fill it in or remove it.';
  if (p.image && !p.imageText.trim()) return 'Say in a few words what the picture shows.';
  return '';
}
