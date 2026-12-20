// R136 app half: words for "My access" and the Wallet, to vibeloop2's fixed shapes (GET /me/access, GET /me/wallet). The server decides; this only says it.
export type Mode = 'glow' | 'hush';
export type Why = 'legal' | 'switch_off' | 'granted' | 'denied' | 'plan' | 'free' | 'pref_off' | 'not_entitled';
export type AccessItem = { feature: string; allowed: boolean; layer: 1 | 2 | 3 | 4 | 5; why: Why; model?: 'free' | 'paid' | 'partial' | 'denied';
  parts?: string[] | null; price?: { code: string; amount: number; currency: string; period: 'month' | 'year' | 'once' | null } | null; endsAt?: number | null; pref?: boolean | null; kept?: boolean; left?: number };
export type Group = { key: string; name: string };
export type WalletEntry = { id: string; kind: 'credit' | 'debit' | 'expire' | 'correction'; amount: number; reason: string; at: number; expiresAt?: number | null; category?: string | null };
export type Wallet = { balance: number; available: number; expired: number; notCash: string; history: WalletEntry[]; eligible: string[] };

const LABELS: Record<string, string> = { studio_video: 'Video editing', studio_audio: 'Audio editing', hd_download: 'HD download', uhd_download: '4K download', hd_export: 'HD export', uhd_export: '4K export', ad_free_glow: 'No ads in Glow', ad_free_hush: 'No ads in Hush', watermark_removal: 'Remove watermark',
  exclusive: 'Exclusive content', creator_tools: 'Creator tools', badges: 'Badges', campaigns: 'Campaigns', games: 'Games', subscription: 'Subscription' };
export const labelOf = (f: string) => LABELS[f] ?? f.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase());
const day = (t: number) => new Date(t).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata' });
const PER = { month: 'month', quarter: 'quarter', year: 'year', once: 'one time' } as const;
/** price.amount is paise (price_book). */
export const priceWords = (p: AccessItem['price']) => (p && p.amount > 0 ? `${p.currency === 'INR' ? '₹' : p.currency + ' '}${(p.amount / 100).toLocaleString('en-IN')}${p.period ? ` / ${PER[p.period] ?? p.period}` : ''} incl. GST` : '');

/** One line per feature. Never "yes" unless the server said allowed; never invents a price; never explains a block or an admin rule. */
/** A gift with a number: how many are left, before they are gone. */
const leftWords = (i: AccessItem, $t: (k: string, en: string) => string) => (typeof i.left === 'number' ? ` ${$t('app.kept.left', '{n} left to use.').replace('{n}', String(i.left))}` : '');
export function accessLine(i: AccessItem, $t: (k: string, en: string) => string = (_, en) => en): { state: 'on' | 'price' | 'off' | 'mine'; words: string } {
  if (i.allowed) return { state: 'on', words: i.why === 'granted' ? `Free until ${i.endsAt ? day(i.endsAt) : 'LoopVib ends it'} (LoopVib gift)${i.left === undefined ? '' : '.'}${leftWords(i, $t)}` : i.why === 'free' ? 'Free' : i.endsAt ? `Included until ${day(i.endsAt)}` : 'Included' };
  if (i.kept) return { state: 'off', words: i.endsAt ? $t('app.kept.until', 'Switched off for now. It stays yours until {day}.').replace('{day}', day(i.endsAt)) : $t('app.kept.yours', 'Switched off for now. It stays yours.') };
  if (i.layer === 5) return { state: 'mine', words: 'You turned this off. You can turn it back on.' };
  if (i.layer === 4) { const w = priceWords(i.price); return w ? { state: 'price', words: `${w}. You see the full price and terms before paying.` } : { state: 'off', words: 'Not available on your account yet' }; }
  return { state: 'off', words: 'Not available on your account' };
}
/** The person's own switch shows only where it can matter: allowed, or off by their own choice. It can never widen access. */
export const showsPref = (i: AccessItem) => i.allowed || i.layer === 5;

export const isAccessItem = (x: any): x is AccessItem => !!x && typeof x.feature === 'string' && typeof x.allowed === 'boolean' && [1, 2, 3, 4, 5].includes(x.layer) && typeof x.why === 'string';
export const isWallet = (x: any): x is Wallet => !!x && [x.balance, x.available, x.expired].every(n => Number.isInteger(n) && n >= 0) && Array.isArray(x.history);

export const NOT_CASH = 'Wallet credits can be used for LoopVib purchases only. They are not cash and cannot be withdrawn or sent to anyone.';
export function walletLine(e: WalletEntry): { title: string; sub: string } {
  const plus = e.kind === 'credit' || (e.kind === 'correction' && e.amount > 0);
  const what = { credit: 'Added', debit: 'Used', expire: 'Expired', correction: 'Correction' }[e.kind];
  return { title: `${what} ${plus ? '+' : '−'}${Math.abs(e.amount)}`, sub: `${e.reason} · ${day(e.at)}${e.expiresAt && e.kind === 'credit' ? ` · expires ${day(e.expiresAt)}` : ''}` };
}

// ---- asking for access (R136 §9; features.accessRequests) ----
export type AccessAsk = { id: string; feature: string; mode: Mode | 'both'; status: 'pending' | 'approved' | 'rejected' | 'withdrawn'; reason?: string | null; sentAt: number; decidedAt?: number | null; canResubmit?: boolean };
export const askLine = (a: AccessAsk) => [{ pending: 'Waiting for LoopVib to decide', approved: 'Approved', rejected: 'Not approved', withdrawn: 'You withdrew it' }[a.status] ?? a.status, a.reason ?? '', day(a.decidedAt ?? a.sentAt)].filter(Boolean).join(' · ');
/** Can be asked for: not available, not simply for sale, not one's own choice. The server keeps one request per feature, for both sides together, and says itself whether it may be asked again. */
export function canAsk(i: AccessItem, asks: AccessAsk[]): boolean {
  if (i.allowed || ![3, 4].includes(i.layer) || priceWords(i.price)) return false;
  const last = asks.filter(a => a.feature === i.feature).sort((a, b) => b.sentAt - a.sentAt)[0];
  return !last || (last.status !== 'pending' && last.canResubmit === true);
}
/** 409 not_ready: what has to be in place first (vibeloop8, access_requests.py missing()). */
const NEED: Record<string, string> = { mobile: 'confirm your mobile number', verification: 'get the Realmark seal' };
export function notReady(body: any): string | null {
  const d = body?.detail; if (d?.code !== 'not_ready' || !Array.isArray(d.missing)) return null;
  if (d.missing.includes('adult')) return 'This is only for people 18 or older.';   // never an invitation to say so
  const w = d.missing.map((m: unknown) => (typeof m !== 'string' ? '' : m.startsWith('document:') ? `have this document accepted: ${m.slice(9).replace(/_/g, ' ')}` : NEED[m] ?? '')).filter(Boolean);
  return w.length ? `First: ${w.join('; ')}.` : 'Some checks come first.';
}
