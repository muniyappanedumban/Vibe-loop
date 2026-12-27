// Catering & Events admin tab set (owner 28 Dec; switch `catering`, OFF): the words and small sums the tabs use. Pure, no React, so test/catering.test.ts can hold them.
// Server routes are vibeloop5's (/admin/catering/*, .coord/CATERING_28DEC.md section C); both provider kinds go through the same routes with `kind`.

export const TABS = [['overview', 'Overview'], ['providers', 'Providers'], ['kinds', 'Kinds'], ['licences', 'Licences'], ['bookings', 'Bookings'], ['money', 'Money'], ['audit', 'Audit']] as const;
export type Tab = (typeof TABS)[number][0];
export const KINDS = [['', 'Caterers and event planners'], ['catering', 'Caterers'], ['event_plan', 'Event planners']] as const;
export type Kind = '' | 'catering' | 'event_plan';
export const kindWord = (k: string | null | undefined): string => k === 'event_plan' ? 'Event planner' : k === 'catering' ? 'Caterer' : '';

/** Booking states (≤10 letters on the server) in plain words. */
export const STATE_WORDS: Record<string, string> = {
  asked: 'Submitted', quoteNeed: 'Quote needed', quoteSent: 'Quote sent', approval: 'Waiting for the customer', pay: 'Awaiting payment', paying: 'Customer says paid', yes: 'Confirmed',
  prep: 'In preparation', ready: 'Ready', going: 'In progress', came: 'Completed', cancelAsk: 'Cancellation asked', cancelled: 'Cancelled', refundDue: 'Refund pending', refunded: 'Refunded',
  disputed: 'Disputed', no: 'Declined', missed: 'Missed',
};
export const stateWord = (s: string): string => STATE_WORDS[s] ?? s;
/** Provider (store) states as the shop keeps them, in the words of this desk. */
export const PROVIDER_WORDS: Record<string, string> = { draft: 'Pending', sent: 'Under review', open: 'Approved', refused: 'Rejected', paused: 'Suspended' };
export const providerWord = (s: string, reason?: string | null): string => (PROVIDER_WORDS[s] ?? s) + (s === 'sent' && reason ? ' · more info asked' : '');

/** What staff may press on a booking here (POST /admin/catering/bookings/{bid}/{step}); every press needs a reason for the audit. */
export const STEPS: [string, string, string][] = [
  ['outsideYes', 'Paid outside: confirm', 'The customer paid the provider directly and the evidence is fine. LoopVib’s fee stays owed by the provider.'],
  ['outsideNo', 'Paid outside: no', 'The evidence does not show the payment. The booking stays awaiting payment.'],
  ['refund', 'Start a refund', 'Puts the booking on refund pending. Money moves only through the payments desk.'],
  ['refunded', 'Mark refunded', 'Only after the payments desk shows the money went back.'],
  ['disputeClose', 'Close the dispute', 'Both sides were heard. Say what was decided.'],
  ['cancel', 'Cancel', 'Cancels for the customer and the provider; the cancellation rule decides any charge.'],
];
/** The steps that make sense in a state; the server decides for real, this only hides the clearly wrong buttons. */
export const stepsFor = (state: string, outside: boolean): string[] => {
  if (['cancelled', 'refunded', 'no', 'missed'].includes(state)) return [];
  const out: string[] = [];
  if (outside && state === 'paying') out.push('outsideYes', 'outsideNo');
  if (['yes', 'prep', 'ready', 'going', 'came', 'cancelAsk', 'disputed'].includes(state)) out.push('refund');
  if (state === 'refundDue') out.push('refunded');
  if (state === 'disputed') out.push('disputeClose');
  if (!['came', 'refundDue'].includes(state)) out.push('cancel');
  return out;
};

/** The admin-edited name lists (GET|PUT /admin/catering/kinds): key, title, one line. Names only, no money. */
export const LISTS: [string, string, string][] = [
  ['events', 'Event types', 'Wedding, engagement, birthday, corporate, house function…'], ['cuisines', 'Cuisines', 'South Indian, North Indian, Chettinad…'], ['styles', 'Serving styles', 'Buffet, seated, boxed, live counters…'],
  ['diets', 'Diets', 'Veg, Jain, vegan, eggless, allergies…'], ['services', 'Services', 'Delivery, setup, serving, cleanup, equipment…'], ['roles', 'Team roles', 'Owner, manager, head chef, chef, server, supervisor…'],
  ['galleryKinds', 'Gallery kinds', 'Logo, kitchen, food, buffets, events, past work…'], ['aspects', 'Review aspects', 'Food, taste, quantity, hygiene, timeliness, staff, serving, setup, overall'], ['types', 'Provider types', 'Individual, company, event caterer, restaurant, home-based, event planner'],
];
export type Named = string | { id: string; name: string };
export const nameOf = (x: Named): string => typeof x === 'string' ? x : x.name;
/** One line per name in the box; ids are kept for names the server already knows, a new name gets its id from the server. */
export const linesOf = (xs: Named[] | undefined): string => (xs ?? []).map(nameOf).join('\n');
export const namesOf = (text: string, was: Named[] | undefined): Named[] => {
  const known = new Map((was ?? []).filter((x): x is { id: string; name: string } => typeof x !== 'string').map(x => [x.name.trim().toLowerCase(), x]));
  const seen = new Set<string>(); const out: Named[] = [];
  for (const raw of text.split('\n')) { const n = raw.trim().replace(/\s+/g, ' ').slice(0, 60); const k = n.toLowerCase(); if (!n || seen.has(k)) continue; seen.add(k); out.push(known.get(k) ?? n); }
  return out;
};
/** Guest-count slabs as "from-to" lines ("1-25", "26-50", "1001-" for the open top). Sorted, touching, no overlap, or the problem is said. */
export const slabLines = (slabs: [number, number | null][] | undefined): string => (slabs ?? []).map(([a, b]) => b == null ? `${a}-` : `${a}-${b}`).join('\n');
export const slabsOf = (text: string): { slabs: [number, number | null][]; problem: string | null } => {
  const slabs: [number, number | null][] = [];
  for (const raw of text.split('\n')) { const t = raw.trim(); if (!t) continue; const m = /^(\d+)\s*-\s*(\d*)$/.exec(t); if (!m) return { slabs: [], problem: `"${t}" is not from-to, like 26-50` }; slabs.push([Number(m[1]), m[2] ? Number(m[2]) : null]); }
  slabs.sort((a, b) => a[0] - b[0]);
  for (let i = 0; i < slabs.length; i++) { const [a, b] = slabs[i]; if (b != null && b < a) return { slabs: [], problem: `${a}-${b} ends before it starts` }; if (i && slabs[i - 1][1] !== a - 1) return { slabs: [], problem: `A gap or overlap before ${a}` }; if (b == null && i !== slabs.length - 1) return { slabs: [], problem: `Only the last band may be open (${a}-)` }; }
  return { slabs, problem: null };
};
/** Staffing suggestion table: style → role → guests one person serves. */
export type Staffing = Record<string, Record<string, number>>;
export const staffingRows = (s: Staffing | undefined, styles: Named[] | undefined, roles: Named[] | undefined): [string, string, number | ''][] =>
  (styles ?? []).map(nameOf).flatMap(st => (roles ?? []).map(nameOf).map(r => [st, r, s?.[st]?.[r] ?? ''] as [string, string, number | '']));
export const withStaffing = (s: Staffing | undefined, style: string, role: string, perOne: string): Staffing => {
  const n = Math.max(0, Math.floor(Number(perOne) || 0)); const out: Staffing = { ...(s ?? {}), [style]: { ...(s?.[style] ?? {}) } };
  if (n > 0) out[style][role] = n; else delete out[style][role];
  if (!Object.keys(out[style]).length) delete out[style];
  return out;
};

export const rs = (paise: number | null | undefined): string => paise == null ? 'Not set' : `₹${(paise / 100).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
export const when = (ms: number | string | null | undefined): string => !ms ? '' : new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' });
export const monthNow = (d = new Date()): string => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
export const sum = (rows: { amount: number }[] | undefined): number => (rows ?? []).reduce((a, r) => a + (r.amount || 0), 0);
/** The kind filter as the server takes it; empty = both. */
export const kindQs = (k: Kind): string => k ? `&kind=${k}` : '';
/** Where the existing desks show the catering money rules and plans (the fee-rules desk filters by the cater_ prefix, the plans desk by the side). */
export const FEE_RULES_HREF = '#/shop?desk=fees&q=cater_';
export const PLANS_HREF = '#/shop?desk=plans&q=catering';
export const JOIN_FEES_HREF = '#/joinfees';
export const TIMES_HREF = '#/shop?desk=times&q=cater';
/** The tab and kind in the page address, so a link opens the right tab. */
export const fromHash = (hash: string): { tab: Tab; kind: Kind } => {
  const p = new URLSearchParams(hash.split('?')[1] ?? ''); const t = p.get('cat') ?? '', k = p.get('ckind') ?? '';
  return { tab: (TABS.some(([x]) => x === t) ? t : 'overview') as Tab, kind: (k === 'catering' || k === 'event_plan' ? k : '') as Kind };
};
export const PAPER_WORDS: Record<string, string> = { quotation: 'Quotation', confirmation: 'Confirmation', proforma: 'Pro forma invoice', invoice: 'Tax invoice', receipt_advance: 'Receipt, advance', receipt_final: 'Receipt, final', settlement: 'Settlement', credit_note: 'Credit note', refund: 'Refund note' };
export const paperWord = (k: string): string => PAPER_WORDS[k] ?? k;

/** Licences tab (owner 13:30): which paper types each module SHOWS to customers (shown yes/no; the papers themselves and what is asked or needed live on the paper rules desk), and one footer line per module. */
export const MODULES: [string, string][] = [['catering', 'Catering'], ['event_plan', 'Event planners'], ['restaurant', 'Restaurants'], ['shop', 'Shop']];
export const PAPERS: [string, string][] = [['fssai', 'FSSAI licence or registration'], ['gstin', 'GST number'], ['udyam', 'Udyam'], ['business_reg', 'Business registration'], ['regulator_licence', 'Licence for this kind'], ['professional_licence', 'Professional licence'], ['shop_proof', 'Photo of the shop']];
export type Licences = Record<string, Record<string, boolean>>;
export type Footer = Record<string, { text: string; on: boolean }>;
export const FOOTER_MOST = 600;
export const shown = (l: Licences | undefined, module: string, paper: string): boolean => l?.[module]?.[paper] === true;
export const withShown = (l: Licences | undefined, module: string, paper: string, yes: boolean): Licences => ({ ...(l ?? {}), [module]: { ...(l?.[module] ?? {}), [paper]: yes } });
export const footerOf = (f: Footer | undefined, module: string): { text: string; on: boolean } => f?.[module] ?? { text: '', on: false };
/** The line is trimmed to its most; switched on with no text is not a footer, so `on` falls back to false. */
export const withFooter = (f: Footer | undefined, module: string, v: { text?: string; on?: boolean }): Footer => { const was = footerOf(f, module); const text = (v.text ?? was.text).replace(/\s+/g, ' ').trimStart().slice(0, FOOTER_MOST); const on = (v.on ?? was.on) && text.trim().length > 0; return { ...(f ?? {}), [module]: { text, on } }; };
export const PAPER_RULES_HREF = '#/shop?desk=ask-papers';
