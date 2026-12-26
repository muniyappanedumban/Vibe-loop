// The creator's income by source (features.incomePage, OFF; .coord/INCOME_API.md): the words and sums of components/IncomeSources.tsx. The server counts; nothing is worked out or guessed here.
export type Sums = { estimated: number; held: number; waiting: number; approved: number; available: number; paid: number };
/** What is income already: an estimate and what is on hold are not in it. */
export const final = (s: Sums): number => s.waiting + s.approved + s.available + s.paid;
export type LeftOut = { why: string; words: string; count: number };
export type Views = { all: number; counted: number; leftOut: LeftOut[]; perThousand?: number | null };
export type Source = Sums & { key: string; name?: string; how?: string; /** the creator's own yes, where one is asked (views, ads) */ mine?: boolean | null };
export type Income = { on: boolean; eligible: boolean; whyNot?: string[]; from: string; to: string; total: Sums; sources: Source[]; views: Views | null; bars?: { from: string; net: number }[]; /** finalLabels (OFF): every month of the period is closed */ closed?: boolean };
export type Line = { id: string; ref: string; title: string; postId: string | null; at: number; gross: number; fee: number; tax: number; net: number; state: string; views: Views | null };
export type Period = 'day' | 'week' | 'month' | 'year';
type Say = (k: string, d: string) => string;
export const K = 'app.components.Income.';

export const ORDER = ['views', 'ads', 'premium', 'month', 'year', 'brand', 'sponsored', 'gifts', 'tips', 'affiliate', 'courses', 'digital', 'referral', 'campaign'];
export function sourceName(s: { key: string; name?: string }, $t: Say): string {
  switch (s.key) {
    case 'views': return $t(K + 's_views', 'Video views');
    case 'ads': return $t(K + 's_ads', 'Share of advertising');
    case 'premium': return $t(K + 's_premium', 'Videos people buy');
    case 'month': return $t(K + 's_month', 'Monthly subscriptions');
    case 'year': return $t(K + 's_year', 'Yearly subscriptions');
    case 'brand': return $t(K + 's_brand', 'Work with brands');
    case 'sponsored': return $t(K + 's_sponsored', 'Sponsored videos');
    case 'gifts': return $t(K + 's_gifts', 'Gifts in live video');
    case 'tips': return $t(K + 's_tips', 'Tips');
    case 'affiliate': return $t(K + 's_affiliate', 'Sales through your links');
    case 'courses': return $t(K + 's_courses', 'Courses and workshops');
    case 'digital': return $t(K + 's_digital', 'Digital products');
    case 'referral': return $t(K + 's_referral', 'Inviting people');
    case 'campaign': return $t(K + 's_campaign', 'Special campaigns');
    default: return s.name || s.key;
  }
}
/** In the owner's order; a source the server doesn't know a place for comes last. The same source twice is shown once. */
export const sorted = (l: Source[]): Source[] => { const at = (k: string) => { const i = ORDER.indexOf(k); return i < 0 ? ORDER.length : i; }; const seen = new Set<string>(); return l.filter(s => !seen.has(s.key) && !!seen.add(s.key)).sort((a, b) => at(a.key) - at(b.key)); };
/** Only the steps that hold money, in the order money moves. Estimated stands apart: it is not income yet. */
export function steps(s: Sums, $t: Say): { key: string; label: string; paise: number }[] {
  return [{ key: 'estimated', label: $t(K + 'estimated', 'Estimated'), paise: s.estimated }, { key: 'held', label: $t(K + 'held', 'On hold'), paise: s.held }, { key: 'waiting', label: $t(K + 'waiting', 'Being checked'), paise: s.waiting }, { key: 'approved', label: $t(K + 'approved', 'Approved'), paise: s.approved },
    { key: 'available', label: $t(K + 'available', 'Ready to cash out'), paise: s.available }, { key: 'paid', label: $t(K + 'paid', 'Paid out'), paise: s.paid }].filter(x => x.paise !== 0);
}
export function stateName(k: string, $t: Say): string { return steps({ estimated: 1, held: 1, waiting: 1, approved: 1, available: 1, paid: 1 }, $t).find(x => x.key === k)?.label ?? (k === 'reversed' ? $t(K + 'reversed', 'Taken back') : k); }
/** Adds up, or it isn't shown as a sum: counted + left out = all views. */
export const viewsFit = (v: Views): boolean => v.counted + v.leftOut.reduce((a, x) => a + x.count, 0) === v.all;

const two = (n: number) => String(n).padStart(2, '0');
const iso = (d: Date) => `${d.getUTCFullYear()}-${two(d.getUTCMonth() + 1)}-${two(d.getUTCDate())}`;
/** Today in India, wherever the phone is: the server closes days in Indian time. */
export const today = (now = Date.now()) => iso(new Date(now + 19_800_000));
/** One period earlier or later. From the 31st a month ahead or back stays in that month. */
export function move(at: string, p: Period, by: number): string {
  const [y, m, d] = at.split('-').map(Number);
  if (p === 'day' || p === 'week') return iso(new Date(Date.UTC(y, m - 1, d + by * (p === 'week' ? 7 : 1))));
  const t = new Date(Date.UTC(y, m - 1 + by * (p === 'year' ? 12 : 1), 1)); const last = new Date(Date.UTC(t.getUTCFullYear(), t.getUTCMonth() + 1, 0)).getUTCDate();
  return iso(new Date(Date.UTC(t.getUTCFullYear(), t.getUTCMonth(), Math.min(d, last))));
}
export const viewsTyped = (s: string): number | null => { const t = s.trim().replace(/,/g, ''); return /^\d{1,9}$/.test(t) && Number(t) > 0 ? Number(t) : null; };
/** An objection is an ordinary help ticket; the reference tells staff which line it is about. */
export const objection = (l: { title: string; ref: string }, $t: Say) => ({ category: 'payment', subject: $t(K + 'obj_subject', 'Income: {title}').replace('{title}', l.title).slice(0, 120), details: `${$t(K + 'obj_ref', 'Reference: {ref}').replace('{ref}', l.ref)}\n${$t(K + 'obj_what', 'What is not right:')} ` });
