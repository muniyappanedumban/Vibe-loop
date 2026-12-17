// Special accounts: words and small pure helpers (tested). The server decides everything (backend/app/special_accounts.py; features.specialAccounts, OFF).
export type State = 'invited' | 'asked' | 'refused' | 'no' | 'left' | 'ended' | 'proof' | 'soon' | 'paused' | 'on';
export type Need = 'phone' | 'email' | 'papers' | 'fee';
/** What one period costs (the server's own price; null = nothing to pay). */
export type Fee = { amount: number; gst: number | null; place: string | null; days: number };
export type Month = { month: string; orders: number; amount: number; campaigns: number; goal: { what: 'orders' | 'campaigns'; n: number } | null; reached: boolean };
export type Edition = { id: string; number: string; level: string; levelName: string; kind: string; state: State; start: number; end: number; brands: string[]; products: string[]; missing: Need[]; papersSent: number; terms: string;
  yesAt: number | null; note: string; pausedUntil: number | null; tools: string[]; badge: boolean; contact: string | null; goal: Month['goal']; words: string; month?: Month; fee?: Fee | null; paidUntil?: number | null };
export type OpenLevel = { id: string; name: string; about: string; kinds: string[]; tools: string[]; needs: Record<'phone' | 'email' | 'papers', boolean>; terms: string; fee?: Fee | null; auto?: boolean };
export type Mine = { items: Edition[]; hidden: boolean; open: OpenLevel[] };
export const KIND: Record<string, string> = { brand: 'Brand', creator: 'Creator', ambassador: 'Ambassador', partner: 'Business partner', customer: 'Customer', employee: 'Employee', family: 'Family', college: 'College' };
export const STATE: Record<State, string> = { invited: 'Your answer is needed', asked: 'We are looking at it', refused: 'Not accepted', no: 'You said no', left: 'You left', ended: 'Ended', proof: 'Something is missing', soon: 'Starts soon', paused: 'Paused', on: 'On' };
export const TOOL: Record<string, string> = { auto_edits: 'Ready edits for videos', hd_download: 'HD downloads', uhd_download: '4K downloads', watermark_free: 'No watermark', extra_storage: 'More storage', advanced_filters: 'More filters', magic_filters: 'Magic filters',
  story_analytics: 'Numbers for your stories', longer_moments: 'Longer stories', custom_moment_labels: 'Your own story labels', priority_support: 'Help comes first', creator_tools_pro: 'More creator tools', ad_free_glow: 'Glow without ads', business_team: 'A team for your business',
  business_updates: 'Business updates', watch_party: 'Watch together', studio_video: 'Video studio', studio_audio: 'Sound studio', hd_export: 'HD films', uhd_export: '4K films', exclusive_access: 'Early look at new things', community_boost: 'Boost a group' };
export const toolName = (k: string) => TOOL[k] ?? k.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase());
/** Days left, counted up; null when that says nothing (not running, or more than 14 days). */
export const daysLeft = (e: Pick<Edition, 'state' | 'end'>, now: number): number | null => { if (e.state !== 'on' && e.state !== 'paused') return null; const d = Math.ceil((e.end - now) / 86_400_000); return d > 14 ? null : Math.max(0, d); };
/** How far the goal of this month is, 0 to 1. */
export const share = (m: Month | undefined): number => (m?.goal ? Math.min(1, m[m.goal.what] / m.goal.n) : 0);
/** Levels side by side: every benefit that one of them has, and which of them have it. Shown from two levels on. */
export const sideBySide = (ls: readonly Pick<OpenLevel, 'tools'>[]): { tool: string; has: boolean[] }[] => ls.length < 2 ? [] : [...new Set(ls.flatMap(l => l.tools))].map(tool => ({ tool, has: ls.map(l => l.tools.includes(tool)) }));
export const closed = (s: State) => s === 'refused' || s === 'no' || s === 'left' || s === 'ended';
/** May a payment page be opened: only when the payment is the one thing missing, or in the last 14 days of a paid period. The server asks the same. */
export const canPay = (e: Pick<Edition, 'state' | 'missing' | 'fee' | 'paidUntil'>, now: number): boolean => !!e.fee && (e.state === 'proof' ? e.missing.length === 1 && e.missing[0] === 'fee' : e.state === 'on' && !!e.paidUntil && e.paidUntil < now + 14 * 86_400_000);
